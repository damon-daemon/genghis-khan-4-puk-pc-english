"""WinHelp files CKW95.HLP + .CNT, CKW95T.HLP (tutorial): `hlp.py` does the round trip, writes script/hlp_ja.txt and hlpt_ja.txt (all
Japanese lines; k = index keywords, c = contents titles) and, once tl/hlp.txt / tl/hlpt.txt have everything, build/*.HLP / .CNT.
Pictures: hlpgfx.py. From the Suikoden and Daikoukai Jidai III projects.

tl/hlp.txt, tl/hlpt.txt: KEY/PART<TAB>English, one entry per distinct unit = paragraph (titles: part between dashes) without its bullet,
at the place where it first occurs in the two files (script/hlp_units.txt lists them); an entry for another place overrides it there.
KEY = record[.cell], t = topic title, k = index keyword, c = line of the contents. Commands in the text: | font change (optional), { } link,
* picture, > tab, \u00b6 new line. The English must have the same { } * > \u00b6 in the same order (each link keeps its target!).
CKW95.HLP is LZ77 (flags 4) like ours, CKW95T.HLP not packed (flags 0)."""
import bisect, os, re, struct, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hlpgfx, paths


def lz77(d):
    o = bytearray(); i = 0
    while i < len(d):
        f = d[i]; i += 1
        for b in range(8):
            if i >= len(d): break
            if f >> b & 1:
                if i + 1 >= len(d): i = len(d); break
                v = d[i] | d[i + 1] << 8; i += 2
                p = len(o) - (v & 0xfff) - 1
                for k in range((v >> 12) + 3): o.append(o[p + k])
            else:
                o.append(d[i]); i += 1
    return bytes(o)


class Hlp:
    def __init__(self, path):
        d = self.raw = path if isinstance(path, bytes) else open(path, 'rb').read()
        b = struct.unpack_from('<I', d, 4)[0] + 9
        psz = struct.unpack_from('<H', d, b + 4)[0]
        root, _, _, nl = struct.unpack_from('<4h', d, b + 26)
        pg = b + 38; p = root
        for _ in range(nl - 1): p = struct.unpack_from('<h', d, pg + p * psz + 4)[0]
        self.files = {}
        while p != -1:
            o = pg + p * psz
            _, c, _, nxt = struct.unpack_from('<HHhh', d, o); o += 8
            for _ in range(c):
                e = d.index(b'\0', o); off = struct.unpack_from('<I', d, e + 1)[0]
                self.files[d[o:e].decode('ascii')] = d[off + 9:off + 9 + struct.unpack_from('<I', d, off + 4)[0]]
                o = e + 5
            p = nxt
        s = self.files['|SYSTEM']
        self.minor, self.major, self.date, self.flags = struct.unpack_from('<HHIH', s, 2)
        t = self.files['|TOPIC']; self.bsize = 2048 if self.flags == 8 else 4096
        self.heads, self.blocks = [], []
        for i in range(0, len(t), self.bsize):
            self.heads.append(struct.unpack_from('<3i', t, i))
            x = t[i + 12:i + self.bsize]
            self.blocks.append(lz77(x) if self.flags in (4, 8) else x)

    def read(self, pos, n):
        """n bytes at TOPICPOS pos, across blocks (each has a 12-byte header in the address space)"""
        o = b''
        while n:
            k, r = divmod(pos, 0x4000)
            if r < 12: r = 12
            x = self.blocks[k][r - 12:r - 12 + n] if k < len(self.blocks) else b''
            if not x: 
                pos = (k + 1) * 0x4000 + 12
                if k + 1 >= len(self.blocks): break
                continue
            o += x; n -= len(x); pos = k * 0x4000 + r + len(x)
            if n: pos = (k + 1) * 0x4000 + 12
        return o

    def links(self):
        pos = 12
        while pos != -1 and pos // 0x4000 < len(self.blocks):
            h = self.read(pos, 21)
            if len(h) < 21: break
            size, l2, prev, nxt, l1, typ = struct.unpack('<IIiiIB', h)
            body = self.read(pos, size)
            yield pos, typ, l2, body[21:l1], body[l1:], prev, nxt
            if nxt in (-1, 0): break
            pos = nxt



def clong(d, p):
    if d[p] & 1: return (struct.unpack_from('<I', d, p)[0] >> 1) - 0x40000000, p + 4
    return (struct.unpack_from('<H', d, p)[0] >> 1) - 0x4000, p + 2


def cushort(d, p):
    return (struct.unpack_from('<H', d, p)[0] >> 1, p + 2) if d[p] & 1 else (d[p] >> 1, p + 1)


GAME = 'Genghis Khan IV with Power-Up Kit'
MAIN = 'CKW95.HLP'
FILES = {MAIN: ('hlp.txt', GAME + ' - Help'), 'CKW95T.HLP': ('hlpt.txt', 'Genghis Khan IV - Tutorial')}
CAPTIONS = {'main': None, 'subwin': 'Genghis Khan IV - Troubleshooting'}      # |SYSTEM windows; None = the title
CODE = 'cp1252'
MARK = {0x81: '¶', 0x8b: '~', 0x8c: '-', 0xe0: '{', 0xe1: '{', 0xe6: '{', 0xe7: '{', 0xc8: '{', 0xcc: '{', 0xea: '{', 0xeb: '{', 0xee: '{', 0xef: '{', 0x80: '|', 0x82: '^', 0x83: '>', 0x89: '}', 0xe2: '{', 0xe3: '{', 0x86: '*', 0x87: '*', 0x88: '*'}


def para(d, p):
    """marks of one paragraph's commands ('.' = the end), position behind it"""
    p += 4; f = struct.unpack_from('<H', d, p)[0]; p += 2
    if f & 1: _, p = clong(d, p)
    for b in range(1, 7):
        if f >> b & 1: _, p = cushort(d, p)
    if f & 0x100: p += 3
    if f & 0x200:
        n, p = cushort(d, p)
        for _ in range(n - 0x40 if n >= 0x40 else n):
            t, p = cushort(d, p)
            if t & 0x4000: _, p = cushort(d, p)
    out = ''
    while 1:
        c = d[p]; p += 1
        if c == 0xff: return out + '.', p
        out += MARK[c]
        if c == 0x80: p += 2
        elif c in (0x86, 0x87, 0x88):
            t = d[p]; n, p = clong(d, p + 1)
            if t == 0x22: _, p = cushort(d, p)
            p += n
        elif c in (0xe0, 0xe1, 0xe2, 0xe3, 0xe6, 0xe7): p += 4
        elif c in (0xc8, 0xcc, 0xea, 0xeb, 0xee, 0xef): p += 2 + struct.unpack_from('<H', d, p)[0]


def cells(typ, a):
    """(offset of the text length field, its length, its value, [marks of each cell])"""
    _, p = clong(a, 0); q = p; ln, p = cushort(a, p); field = q, p - q, ln
    if typ == 0x20: return field, [para(a, p)[0]]
    n, t = a[p], a[p + 1]; p += 2 + (2 if t in (0, 2) else 0) + 4 * n; out = []
    while struct.unpack_from('<h', a, p)[0] != -1:
        m, p = para(a, p + 5); out.append(m)
    return field, out


AUTO = {'■': '• ', '': '', '\u3000': ' ', '●': '• ', '○': '- ', '・': '• ', '※': '* '}


def show(marks, texts):
    """a cell as one line; '' if it has nothing to translate"""
    o, run = '', ''
    if all(t.strip() in AUTO or t in AUTO for t in texts): return ''
    for m, t in zip(marks, texts):
        if t not in AUTO:
            o += (run.replace('|', '') or run[:1]) if o or run.strip('|') else ''
            o += t; run = ''
        run += m
    return o + run.replace('|', '').rstrip('.^')


def fill(marks, texts, en):
    """the English texts for the cell's commands"""
    out = ['   ' if (t, m) == ('・', '{') else AUTO.get(t, '') for t, m in zip(texts, marks)]    # ・ between links
    hard = [i for i, m in enumerate(marks) if m != '|']
    want = re.sub(r'[^{}*>^¶]', '', show(marks, texts))
    parts = re.split(r'([{}*>^¶])', en)
    got = ''.join(parts[1::2])
    if got != want: raise ValueError('commands %r, should be %r' % (got, want))
    a = 0
    for part, b in zip(parts[::2], hard):
        slots = [i for i in range(a, b + 1) if texts[i] not in AUTO]
        segs = part.split('|') if part else []
        if len(segs) > max(1, len(slots)): raise ValueError('too many | in %r' % part)
        if segs and not slots: slots = [min(a + 1, b)]          # behind the first font change: plain text
        for i, s in zip(slots, segs): out[i] = out[i] + s
        a = b + 1
    return out


def lines(h):
    """(key, Japanese line, marks, texts) of everything"""
    for n, (pos, typ, l2, a, b, prev, nxt) in enumerate(h.links()):
        if typ == 2:
            yield 't%d' % n, b.split(b'\0')[0].decode('cp932'), None, None
            continue
        T = [x.decode('cp932').replace('>', '＞') for x in b.split(b'\0')]; i = 0
        for c, m in enumerate(cells(typ, a)[1]):
            yield ('%d.%d' % (n, c) if typ == 0x23 else '%d' % n), show(m, T[i:i + len(m)]), m, T[i:i + len(m)]
            i += len(m)


LEAD = {'◇': '', '■': '• ', '□': '- ', '●': '• ', '○': '- ', '◎': '• ', '★': '• ', '☆': '• ', '・': '• ', '◆': '• ', '※': 'Note: ', '\u3000': '  ', ' ': ' ', '|': ''}


def units(k, s):
    """[(lead, core, linked)] of a line: its paragraphs (titles: the parts between dashes) without bullet; linked = all of it is one link"""
    out = []
    for p in s.split('－' if k[0] == 't' else '^'):
        n = len(p) - len(p.lstrip(''.join(LEAD))); lead, core = p[:n], p[n:].rstrip('|\u3000 ')
        m = re.fullmatch(r'\{([^{}]*)\}', core.replace('|', ''))
        out.append((lead, m[1].strip('\u3000 ') if m else core, bool(m)))
    return out


def auto(core):
    """English of numbers, signs, Latin letters: the same in half width; None if there is something to translate"""
    t = unicodedata.normalize('NFKC', core.replace('…', '...').replace('―', '-').replace('→', '»').replace('←', '«')).replace('\u3000', ' ')
    return t if re.fullmatch(r'[\x20-\x7e×¶«»]*', t) else None


def all_lines(f):
    """(key, Japanese) of everything in a file: topics, keywords, contents"""
    h = Hlp(paths.orig(f))
    for k, s, _, _ in lines(h):
        if s: yield k, s
    for i, w in enumerate(words(h)): yield 'k%d' % i, w
    if f == MAIN:
        for i, l in enumerate(open(paths.orig('CKW95.CNT'), 'rb').read().decode('cp932').splitlines()):
            if l[:1].isdigit(): yield 'c%d' % (i + 1), l.split(' ', 1)[1].partition('=')[0]


def first():
    """{core: (file, key/part)} in order: every distinct unit that needs English, both files, with the place it first occurs"""
    D = {}
    for f in FILES:
        for k, s in all_lines(f):
            for i, (_, c, _) in enumerate(units(k, s)):
                if auto(c) is None: D.setdefault(c.replace('|', ''), (f, '%s/%d' % (k, i), c))
    return D


def load():
    """({core: English}, {(file, key/part): English}, [errors])"""
    T, errs = {}, []
    for f, (tl, _) in FILES.items():
        for l in open(os.path.join(paths.TL, tl), encoding='utf-8'):
            if l[0] != '#' and l.strip():
                k, v = l.rstrip('\n').split('\t', 1)
                if (f, k) in T: errs.append('%s %s twice' % (f, k))
                T[f, k] = v
    D = {}
    for c, (f, k, _) in first().items():
        if (f, k) in T: D[c] = T[f, k]
        else: errs.append('%s %s missing: %s' % (f, k, c[:50]))
    return D, T, errs


def translate(f, k, s, D, T, used=None):
    """English of a line, None if a unit is missing; a file's own entry for key/part goes before the shared one"""
    o = []
    for i, (lead, c, linked) in enumerate(units(k, s)):
        at = f, '%s/%d' % (k, i)
        if used is not None: used.add(at)
        e = T.get(at, D.get(c.replace('|', ''), auto(c)))
        if e is None: return None
        if e.count('|') > c.count('|'): e = e.replace('|', '')
        o.append(''.join(LEAD[x] for x in lead) + ('{%s}' % e if linked else e))
    return (' - ' if k[0] == 't' else '^').join(o)


def english(f, h, D, T):
    """{key: English line or list of texts}, [errors]"""
    out, errs, used = {}, [], set()
    for k, s, marks, texts in lines(h):
        if not s:
            out[k] = [AUTO.get(t, t.replace('\u3000', ' ')) for t in texts] if marks else ''
            continue
        e = translate(f, k, s, D, T, used)
        if e is None: errs.append('%s missing: %s' % (k, s[:50])); continue
        try:
            e.encode(CODE); out[k] = fill(marks, texts, e) if marks else e.replace('|', '')
        except ValueError as x: errs.append('%s: %s' % (k, x))
    for i, w in enumerate(words(h)):                        # , and : in a keyword would start a sub-entry in the index
        e = translate(f, 'k%d' % i, w, D, T, used)
        if e is None: errs.append('k%d missing: %s' % (i, w))
        else: out['k%d' % i] = re.sub(r', (?!\.)', ' / ', e.replace(': ', ' - ')).replace('|', '').strip()
    errs += ['%s unknown' % k for g, k in T if g == f and k[0] != 'c' and (g, k) not in used]
    return out, errs


def leaves(d, read):
    """entries of a B+ tree; read(d, offset) -> (entry, next offset)"""
    psz = struct.unpack_from('<H', d, 4)[0]
    p, nl = struct.unpack_from('<h', d, 26)[0], struct.unpack_from('<h', d, 32)[0]
    for _ in range(nl - 1): p = struct.unpack_from('<h', d, 38 + p * psz + 4)[0]
    while p != -1:
        o = 38 + p * psz; _, c, _, p = struct.unpack_from('<HHhh', d, o); o += 8
        for _ in range(c):
            e, o = read(d, o); yield e


def word(d, o):
    e = d.index(b'\0', o); return (d[o:e],) + struct.unpack_from('<Hi', d, e + 1), e + 7


def words(h):
    return [w.decode('cp932') for w, _, _ in leaves(h.files['|KWBTREE'], word)] if '|KWBTREE' in h.files else []


def tree(d, items):
    """B+ tree like d with items [(key bytes, value bytes)], sorted -> (bytes, first entry of each page)"""
    psz = struct.unpack_from('<H', d, 4)[0]; pages, first = [], []
    for i, (k, v) in enumerate(items):
        if not pages or 8 + sum(map(len, pages[-1])) + len(k + v) > psz: pages.append([]); first.append(i)
        pages[-1].append(k + v)
    out = b''
    for i, pg in enumerate(pages):
        b = b''.join(pg)
        out += (struct.pack('<HHhh', psz - 8 - len(b), len(pg), i - 1, i + 1 if i + 1 < len(pages) else -1) + b).ljust(psz, b'\0')
    n = len(pages)
    if n > 1:
        b = b''.join(items[f][0] + struct.pack('<h', i + 1) for i, f in enumerate(first[1:]))
        assert len(b) + 6 <= psz
        out += (struct.pack('<HHh', psz - 6 - len(b), n - 1, 0) + b).ljust(psz, b'\0')
    head = d[:24] + struct.pack('<hhhhI', n if n > 1 else 0, -1, n + (n > 1), 1 + (n > 1), len(items))
    return head[:22] + b'\0\0' + struct.pack('<hhhhhI', 0, *struct.unpack('<hhhhI', head[24:])) , out, first


SLACK = 500                     # room for the second pass: the real numbers pack worse


class Packer:
    """LZ77 of one topic block, record by record"""
    def __init__(self): self.raw, self.tok, self.at, self.size = b'', [], {}, 0

    def add(self, rec, room):
        """False (and nothing done) if the packed block would get larger than room"""
        d = self.raw + rec; i = len(self.raw); tok = []; new = []
        while i < len(d):
            best = 0
            for j in reversed(self.at.get(d[i:i + 3], ())[-60:] if i + 3 <= len(d) else ()):
                if i - j > 4096: break
                n = 3
                while n < 18 and i + n < len(d) and d[j + n] == d[i + n]: n += 1
                if n > best: best, src = n, j
                if n == 18: break
            n = best or 1
            tok.append(struct.pack('<H', (best - 3) << 12 | (i - src - 1)) if best else d[i:i + 1])
            for k in range(i, i + n):
                if k + 3 <= len(d): self.at.setdefault(d[k:k + 3], []).append(k); new.append(d[k:k + 3])
            i += n
        size = self.size + sum(map(len, tok)); n = len(self.tok) + len(tok)
        if size + (n + 7) // 8 > room or len(d) > 0x4000 - 12:
            for k in reversed(new): self.at[k].pop()
            return False
        self.raw, self.size = d, size; self.tok += tok
        return True

    def packed(self):
        o = b''
        for i in range(0, len(self.tok), 8):
            g = self.tok[i:i + 8]
            o += bytes([sum((len(t) == 2) << b for b, t in enumerate(g))]) + b''.join(g)
        return o


def rebuild(h, en=None, title_en=None, pics=None):
    """the whole file with the texts of english(); en=None: the Japanese ones, for the round-trip test"""
    recs, spans, n, blk = [], [], 0, None
    enc = lambda s: s.encode(CODE)
    for i, (pos, typ, l2, a, b, prev, nxt) in enumerate(h.links()):
        if pos // 0x4000 != blk: blk, n = pos // 0x4000, 0
        T = b.split(b'\0'); ln = 0
        if typ == 2:
            if en: T[0] = enc(en['t%d' % i])
        else:
            (q, w, ln), C = cells(typ, a)
            if en:
                new = []
                for c, m in enumerate(C): new += en['%d.%d' % (i, c) if typ == 0x23 else '%d' % i]
                assert len(new) == len(T) - 1, i
                T = [enc(t) for t in new] + [b'']
        old = blk << 15 | n; n += ln
        nb = b'\0'.join(T)
        if typ != 2:
            v = ln + len(nb) - len(b)
            a = a[:q] + (bytes([v << 1]) if v < 128 else struct.pack('<H', v << 1 | 1)) + a[q + w:]
            ln = v
        spans.append((old, i)); recs.append([pos, typ, a, nb, ln])
    # new places: no record goes over a block end
    blocks, place, offs = [Packer()], [], []; n = 0
    for pos, typ, a, b, ln in recs:
        rec = struct.pack('<IIiiIB', 21 + len(a + b), len(b), pos, pos, 21 + len(a), typ) + a + b     # the real places come later
        if not blocks[-1].add(rec, h.bsize - 12 - SLACK):
            blocks.append(Packer()); n = 0
            assert blocks[-1].add(rec, h.bsize - 12 - SLACK)
        k = len(blocks) - 1
        place.append(k * 0x4000 + 12 + len(blocks[-1].raw) - len(rec)); offs.append(k << 15 | n); n += ln
    where = {r[0]: p for r, p in zip(recs, place)}; where[-1] = -1
    olds = [s[0] for s in spans]

    def toff(v):                                            # TOPICOFFSET: old -> new, to the start of its record
        if v == -1: return -1
        k = bisect.bisect_right(olds, v) - 1
        while k and olds[k - 1] == olds[k]: k -= 1          # headers have length 0
        return offs[k] + (v - olds[k] if not en else 0)
    out, blocks = b'', [Packer()]; heads = []; last = lastt = -1; first = None
    heads.append([-1, 12, 12])
    for i, (r, p) in enumerate(zip(recs, place)):
        pos, typ, a, b, ln = r
        prev, nxt = place[i - 1] if i else -1, place[i + 1] if i + 1 < len(recs) else -1
        if typ == 2:
            _, bb, bf, num, ns, sc, nt = struct.unpack('<7i', a)
            end = where[nt] if nt != -1 else (place[-1] + 21 + len(recs[-1][2] + recs[-1][3]))
            a = struct.pack('<7i', end - p, toff(bb), toff(bf), num, where[ns], where[sc], where[nt])
        rec = struct.pack('<IIiiIB', 21 + len(a) + len(b), len(b), prev, nxt, 21 + len(a), typ) + a + b
        if p // 0x4000 == len(blocks):
            blocks.append(Packer()); heads.append([prev, p, lastt])
        if typ == 2:
            lastt = p
        assert blocks[-1].add(rec, h.bsize - 12), 'block %d overflows' % (len(blocks) - 1)
    heads[0][2] = 12
    topic = b''.join((struct.pack('<3i', *hd) + bl.packed()).ljust(h.bsize, b'\0') for hd, bl in zip(heads, blocks))
    F = dict(h.files); F['|TOPIC'] = topic

    def put(name, items):
        hd, body, first = tree(F[name], items); F[name] = hd + body
        return first
    put('|CONTEXT', [(struct.pack('<I', k), struct.pack('<i', toff(v))) for k, v in
                     leaves(F['|CONTEXT'], lambda d, o: (struct.unpack_from('<Ii', d, o), o + 8))])

    def title(d, o):
        e = d.index(b'\0', o + 4); return (struct.unpack_from('<i', d, o)[0], d[o + 4:e]), e + 1
    name = {o: r[3].split(b'\0')[0] for r, o in zip(recs, offs) if r[1] == 2}
    put('|TTLBTREE', [(struct.pack('<i', toff(v)), name[toff(v)] + b'\0') for v, t in leaves(F['|TTLBTREE'], title)])

    F['|SYSTEM'] = system(F['|SYSTEM'], title_en if en else None)
    if '|CTXOMAP' in F:                                     # map ids (WinHelp HELP_CONTEXT) -> topics
        m = F['|CTXOMAP']; c = struct.unpack_from('<H', m)[0]
        F['|CTXOMAP'] = m[:2] + b''.join(struct.pack('<Ii', k, toff(v)) for k, v in struct.iter_unpack('<Ii', m[2:2 + 8 * c]))
    if en: F['|FONT'] = font(F['|FONT']); F.update(pics or {})
    if '|KWBTREE' not in F: return container(h.raw, F)
    K = {}
    for i, (w, c, o) in enumerate(leaves(F['|KWBTREE'], word)):
        w = enc(en['k%d' % i]) if en else w
        L = K.setdefault(w, [])
        L += [v for v in map(toff, struct.unpack_from('<%di' % c, F['|KWDATA'], o)) if v not in L]
    items, data = [], b''
    for w in sorted(K, key=lambda w: (w.lower(), w)) if en else K:
        items.append((w + b'\0', struct.pack('<Hi', len(K[w]), len(data)))); data += struct.pack('<%di' % len(K[w]), *K[w])
    first = put('|KWBTREE', items)
    F['|KWDATA'] = data
    F['|KWMAP'] = struct.pack('<H', len(first)) + b''.join(struct.pack('<IH', f, i) for i, f in enumerate(first))
    return container(h.raw, F)


def font(f):
    n, _, _, at = struct.unpack_from('<4H', f); w = (at - 8) // n; out = b''
    for i in range(n):
        s = f[8 + i * w:8 + i * w + w].split(b'\0')[0]
        out += (s if s in (b'Symbol', b'Courier') else b'Arial').ljust(w, b'\0')
    return f[:8] + out + f[at:]


def system(s, title):
    """compressed; title: None = the Japanese records stay"""
    out, o = s[:10] + struct.pack('<H', 4), 12
    while o < len(s):
        t, n = struct.unpack_from('<HH', s, o); x = s[o + 4:o + 4 + n]; o += 4 + n
        if title:
            if t == 1: x = title.encode() + b'\0'
            if t == 4 and x.startswith(b'CB('): x = b'CB("btn_exit","E&xit","Exit()")\0'
            if t == 6:                                      # window: flags, type[10], name[9], caption[51]
                name = x[12:21].split(b'\0')[0].decode()
                x = x[:21] + (CAPTIONS[name.lower()] or title).encode().ljust(51, b'\0') + x[72:]
            if t == 9: x = x[:8] + struct.pack('<H', 0x409) + x[10:]
            if t == 11: x = bytes([0, 0]) + x[2:]           # ANSI_CHARSET
        out += struct.pack('<HH', t, len(x)) + x
    return out


def container(raw, F):
    """header, directory (same names, new places), files in their old order"""
    at = struct.unpack_from('<I', raw, 4)[0]; size = struct.unpack_from('<I', raw, at)[0]
    d = bytearray(raw[at:at + size]); out = b''; base = 16 + size; slot = {}
    psz = struct.unpack_from('<H', d, 13)[0]; root, _, _, nl = struct.unpack_from('<4h', d, 35); p = root    # walk the tree:
    for _ in range(nl - 1): p = struct.unpack_from('<h', d, 47 + p * psz + 4)[0]        # unused page ends hold old names
    while p != -1:
        o = 47 + p * psz; _, c, _, p = struct.unpack_from('<HHhh', d, o); o += 8
        for _ in range(c): e = d.index(b'\0', o); slot[bytes(d[o:e]).decode('ascii')] = e + 1; o = e + 5
    assert set(slot) == set(F)
    for name in sorted(F, key=lambda n: struct.unpack_from('<I', d, slot[n])[0]):
        flags = raw[struct.unpack_from('<I', d, slot[name])[0] + 8]
        struct.pack_into('<I', d, slot[name], base + len(out))
        out += struct.pack('<IIB', 9 + len(F[name]), len(F[name]), flags) + F[name]
    return raw[:4] + struct.pack('<Iii', 16, -1, base + len(out)) + bytes(d) + out


def contents(D, T):
    """CKW95.CNT"""
    out, errs = [], []
    for i, l in enumerate(open(paths.orig('CKW95.CNT'), 'rb').read().decode('cp932').splitlines()):
        if l.startswith(':Title'): l = ':Title ' + FILES[MAIN][1]
        elif l[:1].isdigit():
            n, t = l.split(' ', 1); t, eq, to = t.partition('=')
            e = translate(MAIN, 'c%d' % (i + 1), t, D, T)
            if not e: errs.append('CNT missing: ' + t); continue
            l = n + ' ' + e.strip() + eq + to
        out.append(l)
    return ('\r\n'.join(out) + '\r\n').encode('ascii'), errs


def build():
    """[(name, bytes)] for the pack, [errors]"""
    D, T, bad = load(); out = []
    for f, (_, title) in FILES.items():
        h = Hlp(paths.orig(f)); en, errs = english(f, h, D, T); bad += ['%s %s' % (f, e) for e in errs]
        if not errs: out.append((f, rebuild(h, en, title, hlpgfx.pictures(f, h.files))))
        if f == MAIN:
            c, e = contents(D, T); bad += e; out.append(('CKW95.CNT', c))
    return ([] if bad else out), bad


def targets(h, blob):
    """problems: every map id, context and keyword of the new file must lead to the same topic as in the original"""
    def tops(x):
        T, n, blk, num = {}, 0, None, 0
        for pos, typ, _, a, b, _, _ in x.links():
            if pos // 0x4000 != blk: blk, n = pos // 0x4000, 0
            if typ == 2: num += 1; T[blk << 15 | n] = num
            else:
                T.setdefault(blk << 15 | n, num); n += cells(typ, a)[0][2]
        ks = sorted(T); return lambda v: T[ks[bisect.bisect_right(ks, v) - 1]] if v != -1 else 0
    g = Hlp(blob); A, B = tops(h), tops(g); bad = []
    rd = lambda d, o: (struct.unpack_from('<Ii', d, o), o + 8)
    a, b = (dict(leaves(x.files['|CONTEXT'], rd)) for x in (h, g))
    bad += ['context %x' % k for k in a if A(a[k]) != B(b[k])]
    a, b = (list(struct.iter_unpack('<Ii', x.files['|CTXOMAP'][2:])) for x in (h, g))
    bad += ['map id %d' % k for (k, v), (_, w) in zip(a, b) if A(v) != B(w)]
    la, lb = ([struct.unpack('<7i', r[3]) for r in x.links() if r[1] == 2] for x in (h, g))
    bad += ['browse %d' % i for i, (p, q) in enumerate(zip(la, lb)) if A(p[1]) != B(q[1]) or A(p[2]) != B(q[2])]
    return bad


def selftest(h):
    """problems of an unchanged rebuild"""
    blob = rebuild(h); n = Hlp(blob); same = lambda x: [(r[1], r[2], r[3] if r[1] != 2 else 0, r[4]) for r in x.links()]
    kw = lambda x: [(w, c) for w, c, _ in leaves(x.files['|KWBTREE'], word)] if '|KWBTREE' in x.files else []
    moved = ('|CONTEXT', '|CTXOMAP', '|KWBTREE', '|KWDATA', '|KWMAP', '|TOPIC', '|TTLBTREE')     # hold places; checked by targets
    return ([] if same(n) == same(h) else ['texts']) + ([] if kw(n) == kw(h) else ['keywords']) + targets(h, blob) + \
        [k for k in h.files if k not in moved and h.files[k] != n.files.get(k) and not (k == '|SYSTEM' and h.flags != n.flags)]


def main():
    for f, (tl, _) in FILES.items():
        out = ['%s\t%s' % x for x in all_lines(f)]
        open(os.path.join(paths.SCRIPT, tl.replace('.txt', '_ja.txt')), 'w').write('\n'.join(out) + '\n')
        print(f, len(out), 'lines; round trip', selftest(Hlp(paths.orig(f))) or 'ok')
    N = first(); open(os.path.join(paths.SCRIPT, 'hlp_units.txt'), 'w').write(''.join('%s\t%s\t%s\n' % v for v in N.values()))
    print(len(N), 'distinct units,', sum(map(len, N)), 'characters')
    if all(os.path.exists(os.path.join(paths.TL, tl)) for tl, _ in FILES.values()):
        B, errs = build()
        print(len(errs), 'errors'); print('\n'.join(errs[:40]))
        for n, b in B:
            open(os.path.join(paths.BUILD, n), 'wb').write(b)
            print(n, len(b), (targets(Hlp(paths.orig(n)), b) or 'targets ok') if n in FILES else '')
        if errs: sys.exit('help not built')


if __name__ == '__main__':
    main()
