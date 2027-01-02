"""Names in the scenario files SCEDAT1-4.CK and the name pools of NEWNAME.CK.

All records have a fixed size; a name is a NUL-terminated, space-padded (NEWNAME: zero-padded) field of CAP bytes. English replaces
it in place, so the files keep their size and layout. SCEDAT header: u16, title (17 bytes), intro (500 bytes, from 0x13).

  tl/scedat.txt    "SCEDATn:offset<TAB>English" (hex offset of the name field), "SCEDATn:title" / ":intro"
  tl/newname.txt   "offset<TAB>English"

  scedat.py import   make both files: names from our PS1 release + script/names_pc.txt (Japanese<TAB>English, git-ignored; wins);
                     title / intro lines are kept
  scedat.py check    field sizes, names left in Japanese"""
import os, struct, sys, textwrap

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths

TL = os.path.join(paths.TL, 'scedat.txt')
TLN = os.path.join(paths.TL, 'newname.txt')
PC = os.path.join(paths.SCRIPT, 'names_pc.txt')
HEADER_END, INTRO = 0x207, 0x13             # title 17 bytes at 2, intro 500 bytes
CAP = {'regions/seas/islands': 15, 'countries': 19, 'cities': 21, 'goods': 11, 'technologies': 23, 'unit types': 13, 'people': 17,
       'consorts': 17}
K = list(CAP)
# (first name field, record size, records) by file, in the order of CAP
TABLES = {
    'SCEDAT1': ((0x208, 19, 56), (0x62f, 82, 30), (0xfcb, 61, 42), (0x19cd, 21, 31), (0x1c59, 26, 80), (0x2478, 18, 24),
                (0x262a, 51, 204), (0x4ecd, 24, 31)),
    'SCEDAT2': ((0x208, 19, 56), (0x62f, 76, 27), (0xe33, 61, 41), (0x17f8, 21, 31), (0x1a84, 26, 80), (0x22a3, 18, 24),
                (0x2455, 51, 149), (0x4203, 24, 27)),
    'SCEDAT3': ((0x208, 19, 56), (0x62f, 72, 25), (0xd37, 61, 38), (0x1645, 21, 31), (0x18d1, 26, 80), (0x20f0, 18, 24),
                (0x22a2, 51, 145), (0x3f84, 24, 25)),
    'SCEDAT4': ((0x208, 19, 56), (0x62f, 80, 29), (0xf3f, 61, 37), (0x1810, 21, 31), (0x1a9c, 26, 80), (0x22bb, 18, 24),
                (0x246d, 51, 126), (0x3d86, 24, 29))}
FILES = [n + '.CK' for n in TABLES]
NEWNAME = 'NEWNAME.CK'
TOWNS = 42                                   # first town section


def norm(s):
    return s.replace('\u2212', '\uff0d')


def field(d, o, cap, pad=b' '):
    """Japanese of a clean field, None if it is not text + NUL + padding"""
    f = bytes(d[o:o + cap])
    n = f.find(b'\0')
    if n < 1 or f[n + 1:].strip(pad):
        return None
    try:
        return norm(f[:n].decode('cp932'))
    except UnicodeDecodeError:
        return None


def names(name, d):
    """[(offset, kind, Japanese)]; cells that hold no text are left out"""
    return [(o + size * i, k, jp) for k, (o, size, n) in zip(K, TABLES[name]) for i in range(n)
            for jp in [field(d, o + size * i, CAP[k])] if jp]


def slots(d):
    """NEWNAME: [(offset, size, section)]: sections of u16 count + names; countries 19 bytes, towns 21"""
    out, o, sec = [], 0, 0
    while o < len(d):
        n, size = struct.unpack_from('<H', d, o)[0], 19 if sec < TOWNS else 21
        out += [(o + 2 + i * size, size, sec) for i in range(n)]
        o += 2 + n * size
        sec += 1
    assert o == len(d)
    return out


def lines(path):
    return [ln.split('\t', 1) for ln in open(path, encoding='utf-8').read().splitlines() if '\t' in ln and ln[0] != '#']


def fields(name, d):
    """[(offset, size, kind number, padding)] of every text field of a clean file, in file order (for the pack: ck4pak.py)"""
    if name == NEWNAME:
        return [(o, n, int(sec >= TOWNS), 0) for o, n, sec in slots(d)]
    return [(2, INTRO - 2, 254, 32), (INTRO, HEADER_END - INTRO, 255, 32)] + sorted(
        (o, CAP[k], K.index(k), 32) for o, k, _ in names(name[:-3], d))


def load():
    """{file: {offset or 'title' / 'intro': English}}"""
    out = {n: {} for n in TABLES}
    for key, en in lines(TL) if os.path.exists(TL) else ():
        f, at = key.split(':')
        out[f][at if at in ('title', 'intro') else int(at, 16)] = en
    return out


def put(d, o, cap, en, pad, what, errs):
    b = en.encode('ascii')
    if len(b) >= cap:
        errs.append('%s "%s": %d > %d' % (what, en, len(b), cap - 1))
    else:
        d[o:o + cap] = b + b'\0' + pad * (cap - len(b) - 1)


def apply():
    """-> [(file name, English bytes)] of the five files"""
    out, errs, tl = [], [], load()
    for name in TABLES:
        clean = open(paths.orig(name + '.CK'), 'rb').read()
        d, en = bytearray(clean), dict(tl[name])
        head = [en.pop(k, None) for k in ('title', 'intro')]
        cap = {o: CAP[k] for o, k, _ in names(name, clean)}
        for o, e in en.items():
            if o not in cap:
                errs.append('%s:%x: not a name field' % (name, o))
            else:
                put(d, o, cap[o], e, b' ', '%s:%x' % (name, o), errs)
        if head[0]:                          # cut here, shown whole by hook/names.c (read_title)
            put(d, 2, INTRO - 2, head[0][:16], b' ', name + ' title', errs)
        if head[1]:
            if len(textwrap.wrap(head[1], 28)) > 16:             # the panel of Choose Players
                errs.append('%s intro: more than 16 lines of 28 letters' % name)
            put(d, INTRO, HEADER_END - INTRO, head[1], b' ', name + ' intro', errs)
        out.append((name + '.CK', bytes(d)))
    clean = open(paths.orig(NEWNAME), 'rb').read()
    d, size = bytearray(clean), {o: n for o, n, _ in slots(clean)}
    for at, e in lines(TLN):
        put(d, int(at, 16), size[int(at, 16)], e, b'\0', 'NEWNAME:' + at, errs)
    out.append((NEWNAME, bytes(d)))
    if errs:
        sys.exit('\n'.join(errs))
    assert all(len(b) == os.path.getsize(paths.orig(n)) for n, b in out)
    return out


def ps1_names():
    """{(kind, Japanese): English} of the PS1 release (what its tl/scedat.txt puts into the fields)"""
    import importlib.util
    sys.path.insert(1, os.path.join(paths.PS1, 'tools', 'dev'))
    spec = importlib.util.spec_from_file_location('ps1_scedat', os.path.join(paths.PS1, 'tools', 'scedat.py'))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    gl, tl, out = m.glossary(), m.load(), {}
    for n, p in m.FILES.items():
        for o, k, jp in m.fields(open(os.path.join(paths.PS1, 'extract', p), 'rb').read(), gl):
            out.setdefault((k, jp), tl[n][o])
    return out


def do_import():
    ps1, pc, old, miss = ps1_names(), dict((norm(a), b) for a, b in lines(PC)), load(), []
    out = ['# generated by tools/scedat.py import (names); title and intro written by hand']
    for name in TABLES:
        out += ['%s:%s\t%s' % (name, k, old[name][k]) for k in ('title', 'intro') if k in old[name]]
        kind = None
        for o, k, jp in names(name, open(paths.orig(name + '.CK'), 'rb').read()):
            if k != kind:
                out.append('# %s %s (at most %d letters)' % (name, k, CAP[k] - 1))
                kind = k
            en = pc.get('%s:%s' % (name[-1], jp)) or pc.get(jp) if (k, jp) not in ps1 else \
                pc.get('%s:%s' % (name[-1], jp)) or ps1[k, jp]
            if en:
                out.append('%s:%05x\t%s' % (name, o, en))
            else:
                miss.append('%s:%05x %s %s' % (name, o, k, jp))
    open(TL, 'w', encoding='utf-8').write('\n'.join(out) + '\n')
    en = {f[0]: f[1].split('\t')[0] for f in lines(os.path.join(paths.PS1, 'notes', 'newname.txt'))}
    d, out, cur = open(paths.orig(NEWNAME), 'rb').read(), [], None
    for o, size, sec in slots(d):
        if sec != cur:
            out.append('# %s pool %d (at most %d letters)' % ('country' if sec < TOWNS else 'town', sec, size - 1))
            cur = sec
        jp = field(d, o, size, b'\0')
        if jp in en:
            out.append('%05x\t%s' % (o, en[jp]))
        else:
            miss.append('NEWNAME:%05x %s' % (o, jp))
    open(TLN, 'w', encoding='utf-8').write('\n'.join(out) + '\n')
    print('\n'.join(miss) or 'all names have English')


def check():
    done, tl = apply(), load()
    for name in TABLES:
        n = names(name, open(paths.orig(name + '.CK'), 'rb').read())
        left = [jp for o, _, jp in n if o not in tl[name]]
        dup = {}
        for o, k, jp in n:
            dup.setdefault((k, tl[name].get(o)), set()).add(jp)
        print('%s: %d names, %d left, title %s, intro %s %s same English: %s' % (
            name, len(n), len(left), 'title' in tl[name], 'intro' in tl[name], left, [(e, *v) for (_, e), v in dup.items() if len(v) > 1]))
    print('NEWNAME: %d of %d names' % (len(lines(TLN)), len(slots(open(paths.orig(NEWNAME), 'rb').read()))))
    return done


if __name__ == '__main__':
    do_import() if sys.argv[1:] == ['import'] else check()
