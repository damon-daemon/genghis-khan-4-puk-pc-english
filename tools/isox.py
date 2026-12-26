"""Extract an ISO 9660 image (primary descriptor, cp932 names). usage: isox.py ISO OUTDIR"""
import os, sys
iso, out = sys.argv[1:]
f = open(iso, 'rb'); size = os.path.getsize(iso)
def rd(lba, n): f.seek(lba * 2048); return f.read(n)
u = lambda b: int.from_bytes(b[:4], 'little')
def walk(lba, n, path):
    d, i = rd(lba, n), 0
    while i < n:
        l = d[i]
        if not l: i = (i // 2048 + 1) * 2048; continue
        r = d[i:i + l]; i += l
        name = r[33:33 + r[32]]
        if name in (b'\0', b'\1'): continue
        s = name.decode('cp932').split(';')[0].rstrip('.')
        assert s not in ('', '.', '..') and '/' not in s and '\\' not in s and '\0' not in s, s
        p = os.path.join(path, s); a, m = u(r[2:]), u(r[10:])
        if r[25] & 2: os.makedirs(p, exist_ok=True); walk(a, m, p)
        else:
            if a * 2048 + m > size: print('BEYOND TRACK', p, a, m)
            open(p, 'wb').write(rd(a, m))
v = rd(16, 2048); assert v[1:6] == b'CD001'
print('volume', v[40:72]); walk(u(v[158:]), u(v[166:]), out)
