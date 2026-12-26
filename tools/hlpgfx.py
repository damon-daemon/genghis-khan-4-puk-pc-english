"""English labels in the pictures (|bmN) of the help files, from tl/hlp_gfx.txt. In a label's box the letters are found by brightness,
replaced by ground from the same row, and the English is drawn in their colour. Sizes stay, so links on a picture (hot spots) fit.

|bm: "lp", u16 1, u32 offset; type 6 = DIB, packing (bit 0 RLE, bit 1 LZ77), sizes as compressed integers, u32 offsets of pixels, hot spots.

Options: l / c / r [line pitch] [oDX,DY = ground from there, white letters with a black edge] then letters: t tiny font, e greyed (embossed),
f fill the box with its commonest colour instead of erasing letters, w white, k black, b black edge, u underline, n no erasing, h pure white letters on a
   dithered map. "\\n" = new line.
Option p alone: text = key of a plate of the game (tools/gfx.py; cmd.N.STATE, state 0 up 1 down 3 off), scaled to the box.
N,N2,.. = the same label in several pictures (TN,TN2 in the tutorial).

usage: hlpgfx.py OUT_PREFIX [T] [N ...]    changed pictures (T: of the tutorial), 2x, old | new (local check)"""
import collections, os, re, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths, pixfont, pixtiny  # noqa: E402

GREEN = 0, 128, 0


def number(d, p, big=True):
    if big and d[p] & 1: return struct.unpack_from('<I', d, p)[0] >> 1, p + 4
    if big or d[p] & 1: return struct.unpack_from('<H', d, p)[0] >> 1, p + 2
    return d[p] >> 1, p + 1


def unrle(d):
    o, i = bytearray(), 0
    while i < len(d):
        c = d[i]; i += 1
        if c & 0x80: o += d[i:i + (c & 0x7f)]; i += c & 0x7f
        else: o += d[i:i + 1] * c; i += 1
    return bytes(o)


def pixels(b):
    """(place, packed length, packing, unpacked length, pixels) of a |bm file"""
    import hlp
    p = 10; v = []
    for big in (1, 1, 0, 0, 1, 1, 1, 1, 1, 1): x, p = number(b, p, big); v.append(x)
    at = 8 + struct.unpack_from('<I', b, p)[0]; raw = b[at:at + v[8]]
    raw = hlp.lz77(raw) if b[9] & 2 else raw; raw = unrle(raw) if b[9] & 1 else raw
    return at, v[8], b[9], len(raw), raw


class Pic:
    """4 / 8 bpp picture; px[y][x] = palette index"""
    def __init__(self, b):
        import hlp
        self.magic = b[:4]; assert b[:4] in (b'lp\1\0', b'lP\1\0') and b[8] == 6 and struct.unpack_from('<I', b, 4)[0] == 8, b[:9]
        p = 10; v = []
        for big in (1, 1, 0, 0, 1, 1, 1, 1, 1, 1): x, p = number(b, p, big); v.append(x)
        self.v, (po, ho) = v, struct.unpack_from('<II', b, p); p += 8
        self.w, self.h, self.bpp, self.pal = v[4], v[5], v[3], b[p:8 + po]; assert self.bpp in (4, 8)
        raw = b[8 + po:8 + po + v[8]]; raw = hlp.lz77(raw) if b[9] & 2 else raw; raw = unrle(raw) if b[9] & 1 else raw
        st = (self.w * self.bpp + 31) // 32 * 4; self.hot = b[8 + ho:8 + ho + v[9]] if v[9] else b''
        rows = [raw[y * st:y * st + st] for y in range(self.h - 1, -1, -1)]
        self.px = [list(r[:self.w]) if self.bpp == 8 else [c for k in r for c in (k >> 4, k & 15)][:self.w] for r in rows]
        self.web = all(v % 51 == 0 for i in {c for r in self.px for c in r} for v in self.pal[i * 4:i * 4 + 3])        # dithered
        self.rgb = [(self.pal[i + 2], self.pal[i + 1], self.pal[i]) for i in range(0, len(self.pal) - 3, 4)]

    def pack(self):
        st = (self.w * self.bpp + 31) // 32 * 4; raw = b''
        for r in reversed(self.px):
            if self.bpp == 4: r = r + [0] * (st * 2 - self.w); r = [r[i] << 4 | r[i + 1] for i in range(0, st * 2, 2)]
            raw += bytes(r) + bytes(st - len(r))
        k = 0                       # not packed: tools/pak.py can then take every unchanged pixel from the player's own file
        v = self.v[:]; v[8] = len(raw)
        big = lambda x: struct.pack('<H', x << 1) if x < 0x8000 else struct.pack('<I', x << 1 | 1)
        o = bytes((6, k)) + big(v[0]) + big(v[1]) + bytes([v[2] << 1, v[3] << 1]) + b''.join(map(big, v[4:]))
        po = len(o) + 8 + len(self.pal)
        return self.magic + struct.pack('<I', 8) + o + struct.pack('<II', po, po + len(raw) if self.hot else 0) + self.pal + raw + self.hot

    def near(self, c): return min(range(len(self.rgb)), key=lambda i: sum((a - b) ** 2 for a, b in zip(self.rgb[i], c)))

    def erase(self, x0, y0, x1, y1):
        """-> colour of the letters that were in the box"""
        L = [(r * 3 + g * 6 + b) / 10 for r, g, b in self.rgb]; P = [(x, y) for y in range(y0, y1) for x in range(x0, x1)]
        v = sorted(L[self.px[y][x]] for x, y in P); mid = v[len(v) // 2]; far = max(mid - v[0], v[-1] - mid); s = 1 if v[-1] - mid > mid - v[0] else -1
        d = {(x, y): (L[self.px[y][x]] - mid) * s for x, y in P}
        c = collections.Counter(self.px[y][x] for x, y in P if d[x, y] >= .8 * far).most_common(1)[0][0]
        flat = collections.Counter(self.px[y][x] for x, y in P).most_common(1)[0][1] > .4 * len(P) and not self.web    # shrunken pictures: faint edges
        ink = {p for p in P if d[p] > (max(.06 * far, 5) if flat else max((.3 if self.web else .2) * far, 12))}
        ink |= {(x + i, y + j) for x, y in ink for i in (-1, 0, 1) for j in (-1, 0, 1)} & set(P); old = [r[:] for r in self.px]
        ground = min((old[y][x] for x, y in P), key=lambda i: abs(L[i] - mid))
        for x, y in ink:
            for e in [k * j for j in range(8, x1 - x0, 8) for k in (1, -1)] + [k * j for j in range(1, x1 - x0) for k in (1, -1)]:
                if x0 <= x + e < x1 and (x + e, y) not in ink: self.px[y][x] = old[y][x + e]; break
            else: self.px[y][x] = ground
        return c

    def text(self, x, y, s, c):
        g = pixfont.glyphs(); g['°'] = (bytes([0] * 3 + [0x40, 0xa0, 0x40] + [0] * 10), 4); col, pts = c, []
        for ch in s:
            if ch in '{}': col = self.near(GREEN) if ch == '{' else c; continue
            for j, r in enumerate(g[ch][0]): pts += [(x + i, y + j - pixfont.TOP, col) for i in range(8) if r >> (7 - i) & 1]
            x += g[ch][1]
        return pts


class Meta(Pic):
    """unpacked metafile (type 8) that holds one 8 bpp DIB (|bm118): the pixels are changed in place"""
    def __init__(self, b):
        self.b, self.hot, self.bpp = b, b'', 8; p = b.index(bytes.fromhex('010009000003')) + 18; assert b[8] == 8 and b[9] == 0
        while struct.unpack_from('<H', b, p + 4)[0] != 0xf43: p += 2 * struct.unpack_from('<I', b, p)[0]
        self.w, self.h, _, bpp, rle = struct.unpack_from('<iiHHI', b, p + 32); assert bpp == 8 and not rle
        self.pal = b[p + 68:p + 68 + 1024]; self.at, self.st = p + 68 + 1024, (self.w + 3) // 4 * 4; self.web = False
        self.px = [list(b[k:k + self.w]) for k in (self.at + y * self.st for y in range(self.h - 1, -1, -1))]
        self.rgb = [(self.pal[i + 2], self.pal[i + 1], self.pal[i]) for i in range(0, 1024, 4)]

    def pack(self):
        o = bytearray(self.b)
        for y, r in enumerate(reversed(self.px)): k = self.at + y * self.st; o[k:k + self.w] = bytes(r)
        return bytes(o)


def load(b): return (Meta if b[8] == 8 else Pic)(b)


def width(s): g = pixfont.glyphs(); return sum(4 if c == '°' else g[c][1] for c in s if c not in '{}') - 1 if s else 0


PLATES = {}


def plates():
    """{key of tools/gfx.py (cmd.N.STATE for the buttons): rows of (r, g, b)}: the English pictures of the game itself"""
    if not PLATES:
        import gfx
        rows = lambda p, pal: [[pal[p[x, y]] for x in range(p.w)] for y in range(p.h)]; pal = gfx.palette()
        for k, _, p in gfx.pictures()[1]: PLATES[k] = rows(p, pal)
        keys = list(gfx.load_tl()['cmd'])
        for i, (_, _, b) in enumerate(gfx.bitmaps()): p, q, _ = gfx.bmp_pic(b); PLATES['cmd.%s.%d' % (keys[i // 4], i % 4)] = rows(p, q)
    return PLATES


def paste(p, box, key):
    """the game's own plate, scaled to the box (which may stand over the edge)"""
    x0, y0, x1, y1 = box; s = plates()[key]; h, w = len(s), len(s[0]); W, H = x1 - x0, y1 - y0; memo = {}
    for y in range(max(0, y0), min(p.h, y1)):
        for x in range(max(0, x0), min(p.w, x1)):
            a, b = (x - x0) * w / W, (x - x0 + 1) * w / W; c, d = (y - y0) * h / H, (y - y0 + 1) * h / H; t = [0, 0, 0]; n = 0
            for j in range(int(c), min(h, -int(-d // 1))):
                for i in range(int(a), min(w, -int(-b // 1))):
                    k = (min(d, j + 1) - max(c, j)) * (min(b, i + 1) - max(a, i))
                    if s[j][i] != (255, 0, 255): n += k; t = [u + v * k for u, v in zip(t, s[j][i])]
            if n > .5 * (b - a) * (d - c):
                t = tuple(round(v / n) for v in t); memo[t] = memo[t] if t in memo else p.near(t); p.px[y][x] = memo[t]


def options(opt): return re.fullmatch(r'([lcr])(g)?(\d+)?(?:o(-?\d+),(-?\d+))?([tefwkbnuh]*)', opt).groups()


def clear(p, box, opt):
    """-> colour for the English"""
    x0, y0, x1, y1 = box; ox, oy, how = options(opt)[3:]
    assert 0 <= x0 < x1 <= p.w and 0 <= y0 < y1 <= p.h, (box, p.w, p.h)
    if ox:
        old = [r[:] for r in p.px]
        for y in range(y0, y1): p.px[y][x0:x1] = old[y + int(oy)][x0 + int(ox):x1 + int(ox)]
        return p.near((255, 255, 255))
    if 'n' in how: return p.near((255, 255, 255) if 'w' in how else (0, 0, 0))
    if 'h' in how:
        ink = {(x, y) for y in range(y0, y1) for x in range(x0, x1) if min(p.rgb[p.px[y][x]]) > 225}; old = [r[:] for r in p.px]
        near = sorted(((i, j) for i in range(-24, 25, 2) for j in range(-24, 25, 2)), key=lambda t: t[0] ** 2 + t[1] ** 2)       # even steps: dither
        for x, y in ink: p.px[y][x] = next((old[y + j][x + i] for i, j in near if 0 <= x + i < p.w and 0 <= y + j < p.h and (x + i, y + j) not in ink), 0)
        return p.near((255, 255, 255))
    if 'f' in how:
        old = [p.px[y][x] for y in range(y0, y1) for x in range(x0, x1)]; L = lambda i: sum(p.rgb[i])
        n = collections.Counter(old); bad = lambda i: max(p.rgb[i]) < 100 or min(p.rgb[i]) > 245 and n[i] < .5 * len(old)         # letters, bright edges
        g = max((i for i in n if not bad(i)), key=lambda i: n[i], default=n.most_common(1)[0][0])
        c = max(set(old), key=lambda i: abs(L(i) - L(g)))
        for y in range(y0, y1): p.px[y][x0:x1] = [g] * (x1 - x0)
    else: c = p.erase(*box)
    return p.near((255, 255, 255)) if 'w' in how else p.near((0, 0, 0)) if 'k' in how else c


def draw(p, box, opt, s, c):
    x0, y0, x1, y1 = box; errs = []; a, grid, step, ox, oy, how = options(opt); tiny = 't' in how
    lines = s.split('\\n'); step = int(step or (8 if tiny else 15)); y = y0 + (y1 - y0 - (len(lines) - 1) * step - (6 if tiny else 9)) // 2
    for t in lines:
        w = pixtiny.width(t) if tiny else width(t)
        if grid: pts = [q for i, ch in enumerate(t[::2]) for q in p.text(x0 + 8 + i * 16, y, ch, c)]; w = 0
        else:
            x = {'l': x0, 'c': x0 + (x1 - x0 - w) // 2, 'r': x1 - w - 1}[a]
            if 'e' in how: c = p.near((128, 128, 128))
            pts = [(i, j, c) for i, j in pixtiny.points(x, y, t)] if tiny else p.text(x, y, t, c)
            if 'e' in how: pts = [(i + 1, j + 1, p.near((255, 255, 255))) for i, j, _ in pts] + pts
        if w > x1 - x0: errs.append('%r is %d, room %d' % (t, w, x1 - x0))
        if 'u' in how: pts = pts + [(i, y + (7 if tiny else 10), c) for i in range(x0, x0 + w)]
        if ox or 'b' in how:
            for x, yy, _ in pts:
                for i in (-1, 0, 1):
                    for j in (-1, 0, 1): p.px[yy + j][x + i] = p.near((0, 0, 0))
        for x, yy, k in pts:
            if 0 <= x < p.w and 0 <= yy < p.h: p.px[yy][x] = k
        y += step
    return errs


def table(name):
    """{number: [(box, options, text)]} of one help file (T before the number: the tutorial)"""
    out = collections.defaultdict(list)
    for l in open(os.path.join(paths.TL, 'hlp_gfx.txt'), encoding='utf-8'):
        if l[0] not in '#\n' and (l[0] == 'T') == (name == 'CKW95T.HLP'):
            n, b, t = l.rstrip('\n').split('\t'); *b, o = b.split()
            for n in n.split(','): out[int(n.lstrip('T'))].append((tuple(map(int, b)), o, t))
    return out


def one(a):
    n, b, labels = a; p = load(b); q = load(p.pack()); assert q.px == p.px and q.hot == p.hot and q.pal == p.pal, n
    for box, opt, t in labels:
        if opt == 'p': paste(p, box, t)
    labels = [l for l in labels if l[1] != 'p']; cs = [clear(p, box, opt) for box, opt, _ in labels]
    errs = ['|bm%d %s' % (n, e) for l, c in zip(labels, cs) for e in draw(p, *l, c)]; return n, p.pack(), errs


def run(jobs):
    """in parallel where fork exists (scripts without a main guard call this), else one by one"""
    import multiprocessing as mp
    if any(l[1] == 'p' for j in jobs for l in j[2]): plates()
    if 'fork' not in mp.get_all_start_methods(): return [one(j) for j in jobs]
    with mp.get_context('fork').Pool(min(8, os.cpu_count() or 1)) as pool: return pool.map(one, jobs, 1)


def pictures(name, files):
    """{'|bmN': new bytes} for one help file"""
    R = run([(n, files['|bm%d' % n], t) for n, t in table(name).items()])
    errs = [e for r in R for e in r[2]]
    for e in errs: print('picture:', e)
    assert not errs, '%d picture labels too wide' % len(errs)
    return {'|bm%d' % n: b for n, b, _ in R}


if __name__ == '__main__':
    import hlp
    from PIL import Image

    def image(p):
        im = Image.new('RGB', (p.w, p.h)); im.putdata([p.rgb[c] for r in p.px for c in r]); return im.resize((p.w * 2, p.h * 2), 0)
    name = 'CKW95T.HLP' if 'T' in sys.argv[2:] else 'CKW95.HLP'; F = hlp.Hlp(paths.orig(name)).files; T = table(name); want = [int(v) for v in sys.argv[2:] if v != 'T'] or sorted(T); sheets = []; x = y = rh = 0; W = 1900
    sheet = Image.new('RGB', (W, 1500), 'gray'); e = []
    R = run([(n, F['|bm%d' % n], T[n]) for n in want])
    for n, b, errs in R:
        e += errs; im = image(load(b))
        if x + im.width > W: x, y, rh = 0, y + rh + 6, 0
        if y + im.height > 1500: sheets.append(sheet); sheet = Image.new('RGB', (W, 1500), 'gray'); x = y = rh = 0
        sheet.paste(im, (x, y)); x += im.width + 6; rh = max(rh, im.height)
    sheets.append(sheet)
    for i, s in enumerate(sheets): s.save('%s%d.png' % (sys.argv[1], i))
    print('\n'.join(e)); print(len(want), 'pictures', len(sheets), 'sheets')
