"""Track 1 of the CloneCD image (MODE1/2352) -> cd/track1.iso. usage: iso.py IMG CCD OUT"""
import re, sys
img, ccd, out = sys.argv[1:]
t = open(ccd, encoding='latin1').read()
end = min(int(m) for m in re.findall(r'\[Entry \d+\][^\[]*?Point=0x02[^\[]*?PLBA=(-?\d+)', t))
n = 0
with open(img, 'rb') as f, open(out, 'wb') as o:
    while n < end:
        b = f.read(2352 * 4096)
        for i in range(0, len(b), 2352):
            s = b[i:i + 2352]
            if n >= end or s[:12] != b'\0' + b'\xff' * 10 + b'\0' or s[15] != 1:
                end = n; break
            o.write(s[16:2064]); n += 1
        if not b: break
print(n, 'sectors')
