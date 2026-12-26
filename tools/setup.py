"""Make orig/ (Power-Up Kit) and base/ (what it needs from the base game) from the files of the two discs, and check them against
tools/files.tsv.

usage: setup.py PUK_DISC BASE_DISC [--write]     root folders of the two discs (default: cd/files, cd_base/files); --write: make files.tsv
from this copy. A raw .img + .ccd is unpacked with tools/iso.py + isox.py first. Files named *.xx_ are SZDD (MS COMPRESS).
Movies stay on the disc."""
import hashlib, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths

TSV = os.path.join(paths.ROOT, 'tools', 'files.tsv')
EXT = {'EX_': 'EXE', 'DL_': 'DLL', 'CK_': 'CK'}


def szdd(d):
    assert d[:8] == b'SZDD\x88\xf0\x27\x33' and d[8] == 0x41
    size = int.from_bytes(d[10:14], 'little')
    win, pos, out, i = bytearray(b' ' * 4096), 4096 - 16, bytearray(), 14
    while i < len(d) and len(out) < size:
        flags = d[i]; i += 1
        for b in range(8):
            if i >= len(d) or len(out) >= size:
                break
            if flags >> b & 1:
                run = (d[i],); i += 1
                for c in run:
                    out.append(c); win[pos] = c; pos = (pos + 1) & 4095
            else:
                p, n = d[i] | (d[i + 1] & 0xf0) << 4, (d[i + 1] & 15) + 3; i += 2
                for k in range(n):
                    c = win[(p + k) & 4095]
                    out.append(c); win[pos] = c; pos = (pos + 1) & 4095
    assert len(out) >= size, (len(out), size)
    return bytes(out[:size])


def files(src):
    """{game file name: bytes} of one disc."""
    out = {}
    for f in sorted(os.listdir(src)):
        n = f.upper()
        if os.path.isdir(os.path.join(src, f)):
            continue
        if n.endswith('.AVI'):
            continue
        d = open(os.path.join(src, f), 'rb').read()
        if d[:4] == b'SZDD':
            d = szdd(d)
            n = n[:-3] + EXT.get(n[-3:], n[-3:])
        out[n] = d
    return out


def main():
    args = [a for a in sys.argv[1:] if a != '--write']
    if len(args) not in (0, 2):
        sys.exit(__doc__)
    cd, cd_base = args or (paths.CD, paths.CD_BASE)
    puk = files(cd)
    need = {f[:-1] + 'K' if f.endswith('.CK') else f for f in puk}
    base = files(cd_base)
    # SETUP.DAT lists the base-game files after its first ";;; needed" heading; those the kit replaces are not used
    text = puk['SETUP.DAT'].decode('cp932')
    names = {ln.split('>')[-1].split(',')[0].strip().upper() for ln in text.splitlines()}
    rows = []
    for folder, have in ((paths.ORIG, puk), (paths.BASE, {n: d for n, d in base.items() if n in names and n not in need})):
        os.makedirs(folder, exist_ok=True)
        for n, d in have.items():
            out = n + '4' if folder == paths.ORIG and n.endswith('.CK') else n
            p = os.path.join(folder, out)
            if not os.path.exists(p) or open(p, 'rb').read() != d:
                open(p, 'wb').write(d); print('wrote', p)
            rows.append('%s\t%s\t%d\t%s' % (os.path.basename(folder), out, len(d), hashlib.sha1(d).hexdigest()))
    rows.sort()
    if '--write' in sys.argv:
        open(TSV, 'w').write('\n'.join(rows) + '\n')
    bad = sorted(set(open(TSV).read().split('\n')[:-1]) ^ set(rows))
    print('\n'.join(bad))
    print('%d files, %s' % (len(rows), 'NOT the known release' if bad else 'all match the known release'))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
