"""Patch pack for the changed data files (MESSAGE.CK ...): build/CK4EN.PAK.

The release can't contain Koei's files, so each changed file is stored as a diff against the clean
game file: COPY ranges of the original + ADD our bytes. The pictures in the help are packed, so a changed label would change all
bytes behind it: the DLL unpacks them behind the original (UNPACK) and COPY takes the unchanged pixels from there, so the
pack holds our letters, not Koei's pictures. Our KOEIDSND.DLL (hook/datafiles.c) reads the
pack at start-up, checks each original (size + CRC-32), writes the patched copy to <game>\\english\\
and redirects the game's opens of that file there. The game files are never changed.

Format (little-endian):
  header  "CK4P" u32 version (2) u32 count
  entry   char name[16] (NUL-padded, game spelling)  u32 orig_size u32 orig_crc
          u32 new_size u32 new_crc  u32 ops_offset u32 ops_length          (40 bytes each)
  ops     uleb size of original + unpacked pictures, then
          tag 3 UNPACK: uleb place, packed length, packing (bit 0 RLE, bit 1 LZ77), length (all of them first)
          | tag 0 ADD: uleb len, len bytes | tag 1 COPY: uleb len, sleb (src - end of last copy)
          | tag 2 END

usage: ck4pak.py make OUT.PAK NAME=NEWFILE ...   (original from orig/, by name)
       ck4pak.py apply PAK FOLDER OUTDIR          (reference decoder, for tests)
       ck4pak.py list PAK"""
import hashlib, os, struct, sys, zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import memo, paths  # noqa: E402

KEY = 12          # bytes hashed per index entry
STEP = 4          # original indexed every STEP bytes
NEAR = 6          # bytes that must fit to go on where the last copy came from
MIN_COPY = 16     # shorter matches stay ADD bytes
ENTRY = struct.Struct('<16s6I')


def uleb(n):
    out = bytearray()
    while True:
        b = n & 0x7f
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def sleb(n):
    return uleb((n << 1) ^ (n >> 63) if n < 0 else n << 1)


def diff(old, new, pics=(), hints={}):
    """Greedy copy/add diff of new against old -> ops bytes. pics: UNPACK entries (place, length, packing, unpacked length, bytes);
    hints: {place in new: (place in old + pictures, length)} = where a picture's pixels come from"""
    ops = bytearray(uleb(len(old) + sum(len(p[4]) for p in pics)))
    for p in pics:
        ops.append(3)
        for v in p[:4]: ops += uleb(v)
    index = {}
    for i in range(0, len(old) - KEY + 1, STEP):
        index.setdefault(old[i:i + KEY], i)
    old += b''.join(p[4] for p in pics)
    lit = bytearray()
    last = 0                     # end of the last copy in old
    diag = 0                     # old place - new place of the last copy or hint
    i, n, inside = 0, len(new), 0        # inside: end of the picture; in it, only its own place in the original counts

    def flush_lit():
        if lit:
            ops.append(0); ops.extend(uleb(len(lit))); ops.extend(lit); lit.clear()

    while i < n:
        if i in hints: diag, inside = hints[i][0] - i, i + hints[i][1]
        j, least = i + diag, NEAR
        if not (0 <= j and j + NEAR <= len(old) and new[i:i + NEAR] == old[j:j + NEAR]):
            j, least = index.get(new[i:i + KEY]) if inside <= i <= n - KEY else None, MIN_COPY
        if j is None:
            lit.append(new[i]); i += 1
            continue
        a, b = i, j                                     # extend backwards into pending literals
        while i - a < len(lit) and b > 0 and new[a - 1] == old[b - 1]:
            a -= 1; b -= 1
        e, f = i, j
        while e + 4096 <= n and new[e:e + 4096] == old[f:f + 4096]:        # whole blocks first (big files)
            e += 4096; f += 4096
        while e < n and f < len(old) and new[e] == old[f] and (e == i or e not in hints):
            e += 1; f += 1
        if e - a < least:
            lit.append(new[i]); i += 1
            continue
        del lit[len(lit) - (i - a):]
        flush_lit()
        ops.append(1); ops.extend(uleb(e - a)); ops.extend(sleb(b - last))
        last = b + (e - a); diag = b - a
        i = e
    flush_lit()
    ops.append(2)
    return bytes(ops)


def apply(old, ops):
    import hlp, hlpgfx
    out = bytearray()
    p = 0
    last = 0

    def rd():
        nonlocal p
        v = s = 0
        while True:
            b = ops[p]; p += 1
            v |= (b & 0x7f) << s; s += 7
            if not b & 0x80:
                return v
    total = rd()
    while True:
        t = ops[p]; p += 1
        if t == 2:
            assert len(old) == total
            return bytes(out)
        if t == 3:
            at, ln, k, size = rd(), rd(), rd(), rd(); d = old[at:at + ln]
            d = hlp.lz77(d) if k & 2 else d; d = hlpgfx.unrle(d) if k & 1 else d
            assert len(d) == size; old += d
            continue
        ln = rd()
        if t == 0:
            out += ops[p:p + ln]; p += ln
        else:
            z = rd(); d = -(z >> 1) - 1 if z & 1 else z >> 1
            src = last + d
            assert 0 <= src and src + ln <= len(old)
            out += old[src:src + ln]; last = src + ln


def pictures(old, new):
    """(UNPACK entries, hints) of a help file: every picture that differs (not the metafile |bm118: it is not packed)"""
    import hlp, hlpgfx
    a, b = hlp.Hlp(old).files, hlp.Hlp(new).files; pics, hints, size, seen = [], {}, len(old), set()
    for k in a:
        if not k.startswith('|bm') or a[k] == b[k] or a[k][8] == 8 or b[k] in seen: continue
        seen.add(b[k]); at, ln, kind, n, raw = hlpgfx.pixels(a[k]); q = hlpgfx.pixels(b[k]); assert q[2] == 0 and 0 <= n - q[3] < 4, k
        pics.append((old.index(a[k]) + at, ln, kind, n, raw)); B = new.find(b[k])
        while B >= 0: hints[B + q[0]] = size, q[3]; B = new.find(b[k], B + 1)              # the same picture may be there twice
        size += n
    return pics, hints


def crc(b):
    return zlib.crc32(b) & 0xffffffff


def make(out, files):
    """files: [(name, new bytes)] -> pack at out."""
    ents, blobs, tools = [], [], memo.files('tools/ck4pak.py', 'tools/hlp*.py')
    off = 12 + ENTRY.size * len(files)
    for name, new in files:
        old = open(paths.orig(name), 'rb').read()

        def ops():
            o = diff(old, new, *(pictures(old, new) if name.upper().endswith('.HLP') else ())); assert apply(old, o) == new; return o
        ops = memo.memo(name + '.ops', (tools, crc(old), hashlib.sha1(new).digest()), ops)
        nm = name.upper().encode()
        assert len(nm) < 16
        ents.append(ENTRY.pack(nm, len(old), crc(old), len(new), crc(new), off, len(ops)))
        blobs.append(ops)
        off += len(ops)
        print('  %-12s %9d -> %9d bytes, ops %d' % (nm.decode(), len(old), len(new), len(ops)))
    with open(out, 'wb') as f:
        f.write(b'CK4P' + struct.pack('<II', 2, len(files)))
        for e in ents:
            f.write(e)
        for b in blobs:
            f.write(b)


def read(pak):
    d = open(pak, 'rb').read()
    assert d[:4] == b'CK4P' and struct.unpack_from('<I', d, 4)[0] == 2
    n = struct.unpack_from('<I', d, 8)[0]
    for k in range(n):
        nm, osz, ocrc, nsz, ncrc, off, ln = ENTRY.unpack_from(d, 12 + ENTRY.size * k)
        yield nm.rstrip(b'\0').decode(), osz, ocrc, nsz, ncrc, d[off:off + ln]


def main(argv):
    if argv[0] == 'make':
        make(argv[1], [(a.split('=', 1)[0], open(a.split('=', 1)[1], 'rb').read()) for a in argv[2:]])
    elif argv[0] == 'list':
        for nm, osz, ocrc, nsz, ncrc, ops in read(argv[1]):
            print('%-12s %9d %08x -> %9d %08x  ops %d' % (nm, osz, ocrc, nsz, ncrc, len(ops)))
    elif argv[0] == 'apply':
        os.makedirs(argv[3], exist_ok=True)
        have = {f.lower(): f for f in os.listdir(argv[2])}
        for nm, osz, ocrc, nsz, ncrc, ops in read(argv[1]):
            old = open(os.path.join(argv[2], have[nm.lower()]), 'rb').read()
            assert len(old) == osz and crc(old) == ocrc, nm + ': not the expected original'
            new = apply(old, ops)
            assert len(new) == nsz and crc(new) == ncrc
            open(os.path.join(argv[3], nm), 'wb').write(new)
            print('ok', nm)
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main(sys.argv[1:])
