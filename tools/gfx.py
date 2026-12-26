"""Japanese text drawn into pictures -> English (tl/gfx.txt). All pictures are 8 bpp; one palette (ITEMSPUK.BMP), the EXE bitmaps
have their own.

MAINCG.CK   raw pixels, sizes in the EXE. Part 1: 499 sprites, table 5de0b0: u16 dx, dy, w, h, u32 offset; top row first (spr).
            Part 2 at f1f44: 56 tiles, table 5df818: u8 w, h, 0, 0, u32 offset; bottom row first (tag).
SMBACK.CK   LS11, 33 pictures of the feast; 32 = 64x32 (back).
ITEMSPUK.BMP  80x80 cells; three crop rotation wheels (pie).
CKW95.EXE   bitmaps 770-809, 45x36: ten buttons of the city window, up / down / focus / off (cmd). Patched in memory (patches()).
Left alone: the logo CK.BMP, signs and book covers that are part of a picture (SMBACK 1, 8; items).

usage: gfx.py OUT.png    all changed pictures, old over new (local check)"""
import os, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import exestr, ls11, paths, pixfont, rsrc, tinyfont  # noqa: E402

TL = os.path.join(paths.TL, 'gfx.txt')
PART2 = 0xf1f44
EDGE = [(a, b) for a in (-1, 0, 1) for b in (-1, 0, 1) if (a, b) != (0, 0)]
STATES = {808: (808, 770, 771, 772), 805: (805, 806, 807, 809)}         # the others: n .. n + 3


class Pic:
    """pixels with (0, 0) = top left"""
    def __init__(self, w, h, data, flip=False, pitch=None):
        self.w, self.h, self.pitch, self.flip = w, h, pitch or w, flip
        self.d = bytearray(data)

    def at(self, x, y):
        return (self.h - 1 - y if self.flip else y) * self.pitch + x

    def __getitem__(self, q):
        return self.d[self.at(*q)]

    def __setitem__(self, q, v):
        self.d[self.at(*q)] = v

    def copy(self):
        return Pic(self.w, self.h, self.d, self.flip, self.pitch)


def load_tl():
    out = {}
    for ln in open(TL, encoding='utf-8'):
        if ln[0] != '#' and '\t' in ln:
            k, v = ln.rstrip('\n').split('\t')
            kind, rest = k.split('.', 1)
            out.setdefault(kind, {})[rest] = v
    return out


def ink(text, bold=False):
    """-> (width, {(x, y)}), y 0 = top of the capitals"""
    g, pts, x = pixfont.glyphs(), set(), 0
    for c in text:
        rows, adv = g[c]
        pts |= {(x + i + b, y - pixfont.TOP) for y, r in enumerate(rows) for i in range(8) if r >> (7 - i) & 1 for b in range(1 + bold)}
        x += adv + bold
    return max(p[0] for p in pts) + 1, pts


def ring(pts):
    return {(x + a, y + b) for x, y in pts for a, b in EDGE} - pts


def nearest(pal, rgb):
    return min(range(256), key=lambda i: sum((a - b) ** 2 for a, b in zip(pal[i], rgb)))


def place(pts, dx, dy):
    return {(x + dx, y + dy) for x, y in pts}


def commonest(v):
    return max(sorted(set(v)), key=v.count)


# ---- plates
GROUND = {461: 100, 462: 73, 463: 134, 464: 241, 465: 245}               # main colour of each sign


def clear(p, box, group, main, pal, more=()):
    """ground of the plate over the old text: the commonest ground colour at that place among the plates of the same colour"""
    x0, y0, x1, y1 = box
    ground = {c for c in range(256) if sum((a - b) ** 2 for a, b in zip(pal[c], pal[main])) < 26 ** 2} if not more else {main, *more}
    old = [q.copy() for q in group]
    for y in range(y0, y1):
        for x in range(x0, x1):
            v = [q[x, y] for q in old if q[x, y] in ground]
            p[x, y] = commonest(v) if v else main


def plate(p, box, ground, text, col, rim=None, shade=None, bold=False):
    clear(p, box, *ground)
    x0, y0, x1, y1 = box
    w, pts = ink(text, bold)
    if w > x1 - x0 + 1:                                         # Ambush: touches the rivet
        raise SystemExit('gfx: %r is %d px wide (%d)' % (text, w, x1 - x0))
    low = 2 if any(c in text for c in 'gpyqj') else 0
    pts = place(pts, (x0 + x1 - w) // 2, (y0 + y1 - 9 - low + 1) // 2)
    if rim is not None:
        for q in ring(pts):
            p[q] = rim
    if shade is not None:
        for q in place(pts, 1, 1) - pts:
            p[q] = shade
    for q in pts:
        p[q] = col


def sprites():
    """(kind, number) -> (file offset, w, h)"""
    va0, d = exestr.Exe().data()
    out = {}
    for i in range(499):
        _, _, w, h, o = struct.unpack_from('<4HI', d, 0x5de0b0 - va0 + 12 * i)
        out['spr', i] = o, w, h
    for i in range(56):
        w, h, _, o = struct.unpack_from('<BBHI', d, 0x5df818 - va0 + 8 * i)
        out['tag', i] = PART2 + o, w, h
    return out


def main_cg(tl, pal):
    d, tab = bytearray(open(paths.orig('MAINCG.CK'), 'rb').read()), sprites()
    get = {k: Pic(w, h, d[o:o + w * h], k[0] == 'tag') for k, (o, w, h) in tab.items() if k[1] in map(int, tl[k[0]])}
    old = {k: p.copy() for k, p in get.items()}
    N = lambda *rgb: nearest(pal, rgb)
    black, white, dark = N(0, 0, 0), N(255, 255, 255), N(22, 22, 22)
    groups = [range(15, 19), range(25, 49, 2), range(26, 49, 2), range(49, 53), range(53, 56)]
    for (kind, n), p in get.items():
        text = tl[kind][str(n)]
        if kind == 'spr':
            plate(p, (3, 3, 40, 22), ([old[kind, n]], GROUND[n], pal), text, black if n in (461, 462, 465) else white, None, None if n in (461, 462, 465) else black)
            continue
        g = next(g for g in groups if n in g)
        same = [old[kind, k] for k in g]
        if n < 19:
            plate(p, (3, 3, 36, 21), (same, 185, pal, (65,)), text, N(20, 100, 110), None, None, True)
        elif n < 49 and n & 1:
            plate(p, (2, 3, 38, 21), (same, 208, pal), text, N(156, 148, 148), None, dark)
        elif n < 53:
            plate(p, (2, 3, 38, 21), (same, 149 if n < 49 else 133, pal), text, white, None, black)
        else:
            plate(p, (2, 2, 36, 21), (same, 185, pal, (185,)), text, N(8, 107, 0) if n == 53 else N(193, 60, 5) if n == 54 else N(110, 30, 190))
    for k, p in get.items():
        o, w, h = tab[k]
        d[o:o + w * h] = p.d
    return bytes(d), old, get


# ---- feast bar
def feast(p, text, pal):
    black = nearest(pal, (0, 0, 0))
    for y in range(4, 28):
        for x in range(5, 59):
            p[x, y] = black
    w, pts = ink(text)
    pts = {(2 * x + a, 2 * y + b) for x, y in pts for a in (0, 1) for b in (0, 1)}
    pts = place(pts, 32 - w, 5)
    out = ring(pts)
    for q in out | ring(pts | out):
        if 3 <= q[0] < 61 and 3 <= q[1] < 29:
            p[q] = nearest(pal, (255, 255, 255) if q in out else (220, 90, 40))
    for q in pts:
        p[q] = nearest(pal, (8, 107, 0))


# ---- crop rotation wheels: box of the old label, centre of the new one
PIES = {'0,0': [((18, 29, 34, 47), (25, 38)), ((46, 26, 62, 52), (55, 38))],
        '1,0': [((18, 25, 34, 42), (27, 33)), ((43, 25, 64, 42), (54, 33)), ((33, 47, 48, 65), (41, 55))],
        '0,8': [((16, 19, 37, 36), (25, 28)), ((43, 19, 64, 36), (54, 28)), ((16, 44, 37, 61), (25, 52)), ((43, 44, 64, 61), (54, 52))]}


def wheel(p, cell, tl, pal):
    cx, cy = (80 * int(v) for v in cell.split(','))
    lum = lambda c: sum(pal[c])
    old = p.copy()
    for (x0, y0, x1, y1), _ in PIES[cell]:
        box = {(x, y): lum(old[cx + x, cy + y]) for x in range(x0, x1) for y in range(y0, y1)}
        mid = sorted(box.values())[int(len(box) * .6)]
        mark = {q for q, v in box.items() if v < mid * .62}
        mark |= {q for q in ring(mark) if q in box and box[q] < mid * .85}
        for x, y in mark:
            near = sorted(((a, b) for a in range(-12, 13, 2) for b in range(-12, 13, 2)), key=lambda s: s[0] ** 2 + s[1] ** 2)
            for a, b in near:                                   # even steps keep the dither
                q = x + a, y + b
                if q in box and q not in mark:
                    p[cx + x, cy + y] = old[cx + q[0], cy + q[1]]
                    break
    for i, (_, (mx, my)) in enumerate(PIES[cell]):
        w, h, pts = tinyfont.render(tl['%s.%d' % (cell, i)], tinyfont.SMALL)
        for x, y in place(pts, cx + mx - w // 2, cy + my - h // 2):
            p[x, y] = nearest(pal, (0, 0, 0))


# ---- buttons of the city window
def bmp_pic(b):
    size, w, h, _, bpp = struct.unpack_from('<IiiHH', b, 0)
    assert bpp == 8
    pal = [(b[size + 4 * i + 2], b[size + 4 * i + 1], b[size + 4 * i]) for i in range(256)]
    return Pic(w, h, b[size + 1024:], True, (w + 3) // 4 * 4), pal, size + 1024


# old sign: columns up to here (rows 17-33) that do not belong to the figure, for the 'up' picture
SIGN = {808: 18, 805: 20, 789: 19, 793: 19, 785: 18, 773: 19, 801: 18, 777: 19, 797: 19, 781: 19}
LIFT = {797: 0}


def button(p, pal, n, state, text):
    s = 1 if state == 1 else 0                                  # pressed: everything 1 px down and right
    x0, y0, x1, y1 = 3 + s, 3 + s, 42 + s, 33 + s
    x1, y1 = min(x1, p.w - 2), min(y1, p.h - 2)
    old = p.copy()
    bg = commonest([p[x, y] for y in range(y0, y1) for x in range(x0, x1)])
    for y in range(16 + s, y1):
        for x in range(x0, SIGN[n] + s + 1):
            p[x, y] = bg
    fx, fy = x0 + 2, y0 + 2                                     # inside the bright edge of the button
    r = min(x1 + 1, p.w - 2)
    edge = {commonest([p[x, y0] for x in range(x0, x1)]), commonest([p[x0, y] for y in range(y0, y1)]),
            commonest([p[r - 1, y] for y in range(y0, y1)])}
    fig = {(x, y): p[x, y] for y in range(y0, y1) for x in range(x0, r)
           if p[x, y] != bg and (x, y) not in place({(0, 0), (0, 1), (1, 0), (1, 1)}, x0, y0) and (fx <= x < x1 and y >= fy or p[x, y] not in edge)}
    top, left, right = min(y for _, y in fig), min(x for x, _ in fig), max(x for x, _ in fig)
    up = LIFT.get(n, top - fy)
    side = 0 if n == 797 else (fx + x1 - 1 - left - right) // 2
    for q in fig:
        p[q] = bg
    for (x, y), c in fig.items():
        if y - up < y1 - 5 or n == 797:                         # no feet below the text
            p[x + side, y - up] = c
    lum = sorted({old[x, y] for y in range(17 + s, y1) for x in range(x0 + 1, SIGN[n] + s)}, key=lambda c: sum(pal[c]))
    dark, light = lum[0], lum[-1]
    w, pts = ink(text)
    low = 2 if any(c in text for c in 'gpyqj') else 0
    pts = place(pts, (x0 + x1 - w) // 2, y1 - 9 - low)
    for q in ring(pts):
        if x0 <= q[0] < x1 and y0 <= q[1] < y1 + 1:
            p[q] = light
    for q in pts:
        p[q] = dark


def bitmaps():
    """-> [(va, old bytes, new bytes)]"""
    res, out = rsrc.resources(), []
    for key, text in load_tl()['cmd'].items():
        n = int(key)
        for state, k in enumerate(STATES.get(n, range(n, n + 4))):
            _, rva, old = res[2, k]
            p, pal, o = bmp_pic(old)
            button(p, pal, n, state, text)
            out.append((rsrc.BASE + rva, old, old[:o] + bytes(p.d)))
    return out


def patches():
    """bitmaps() cut into runs of changed bytes"""
    out = []
    for va, old, new in bitmaps():
        i = 0
        while i < len(old):
            if old[i] == new[i]:
                i += 1
                continue
            j = i
            while j < len(old) and old[j:j + 8] != new[j:j + 8]:
                j += 1
            out.append((va + i, old[i:j], new[i:j]))
            i = j
    return out


def items(d):
    o, _, w, h = struct.unpack_from('<IIii', d, 10)
    return Pic(w, h, d[o:], True), o


def palette():
    d = open(paths.orig('ITEMSPUK.BMP'), 'rb').read()
    return [(d[56 + 4 * i], d[55 + 4 * i], d[54 + 4 * i]) for i in range(256)]


def pictures():
    """-> [(file name, new bytes)], [(name, old Pic, new Pic)]"""
    tl, pal, show = load_tl(), palette(), []
    cg, old, new = main_cg(tl, pal)
    show += [('%s.%d' % k, old[k], new[k]) for k in new]
    sm = open(paths.orig('SMBACK.CK'), 'rb').read()
    p = Pic(64, 32, ls11.unpack(sm, {32})[32])
    q = p.copy()
    feast(q, tl['back']['32'], pal)
    show.append(('back.32', p, q))
    bmp = open(paths.orig('ITEMSPUK.BMP'), 'rb').read()
    it, o = items(bmp)
    was = it.copy()
    for cell in PIES:
        wheel(it, cell, tl['pie'], pal)
        x, y = (80 * int(v) for v in cell.split(','))
        cut = lambda s: Pic(80, 80, bytes(s[x + i, y + j] for j in range(80) for i in range(80)))
        show.append(('pie.' + cell, cut(was), cut(it)))
    return [('MAINCG.CK', cg), ('SMBACK.CK', ls11.replace(sm, {32: bytes(q.d)})), ('ITEMSPUK.BMP', bmp[:o] + bytes(it.d))], show


def build():
    return pictures()[0]


def main():
    from PIL import Image, ImageDraw
    rows, pal = [(k, a, b, palette()) for k, a, b in pictures()[1]], None
    for i, (_, a, b) in enumerate(bitmaps()):
        p, pal, _ = bmp_pic(a)
        rows.append(('cmd %d' % i, p, bmp_pic(b)[0], pal))
    Z, W = 4, 1500
    im, x, y, rh = Image.new('RGB', (W, 6000), (90, 90, 130)), 0, 0, 0
    dr = ImageDraw.Draw(im)
    for k, a, b, pal in rows:
        if x + a.w * Z > W:
            x, y, rh = 0, y + rh, 0
        dr.text((x, y), k, fill=(255, 255, 0))
        for j, p in enumerate((a, b)):
            t = Image.new('RGB', (p.w, p.h))
            t.putdata([pal[p[u, v]] for v in range(p.h) for u in range(p.w)])
            im.paste(t.resize((p.w * Z, p.h * Z), 0), (x, y + 12 + j * (p.h * Z + 2)))
        x, rh = x + a.w * Z + 6, max(rh, 2 * a.h * Z + 18)
    im.crop((0, 0, W, y + rh)).save(sys.argv[1])


if __name__ == '__main__':
    main()
