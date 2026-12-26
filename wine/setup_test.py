"""Fill dump/test/game from orig/, the CD music and LOCAL STAND-INS for the base-game files the Power-Up Kit disc lacks
(notes/survey.md "Missing base game"). Put the real files into base/ and rerun: they win over the stand-ins."""
import os, re, struct
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); P = os.path.dirname(ROOT)
G = os.path.join(ROOT, 'dump', 'test', 'game'); O = os.path.join(ROOT, 'orig'); BASE = os.path.join(ROOT, 'base')
rd = lambda p: open(p, 'rb').read()
def put(n, d): open(os.path.join(G, n), 'wb').write(d)
have = {f.upper(): os.path.join(BASE, f) for f in os.listdir(BASE)} if os.path.isdir(BASE) else {}
fake = []
def standin(n, make):
    if n.upper() in have: put(n.upper(), rd(have[n.upper()]))
    else: put(n.upper(), make()); fake.append(n)
for f in os.listdir(O):
    put(f[:-1] if f.endswith('.CK4') else f, rd(os.path.join(O, f)))
pal = rd(os.path.join(O, 'MENPUK.BMP'))[54:54 + 1024]
def bmp(w, h, c=0):
    s = (w + 3) & ~3
    return struct.pack('<2sIHHI', b'BM', 1078 + s * h, 0, 0, 1078) + struct.pack('<IiiHHIIiiII', 40, w, h, 1, 8, 0, s * h, 0, 0, 256, 0) + pal + bytes([c]) * (s * h)
SIZE = {'Products': (640, 320), 'Events': (560, 480), 'LargeMap': (3200, 2400), 'MidMap': (504, 232), 'BlankMap': (504, 232),
        'AreaMap': (504, 232), 'MaskMap': (504, 232), 'SmallMap': (280, 160)}
for n, (w, h) in SIZE.items(): standin(n + '.bmp', lambda: bmp(w, h, 120))
standin('NewName.ck', lambda: rd(os.path.join(P, 'genghis_khan_4_translation', 'extract', 'DATA', 'NEWNAME.CK')))   # PS1 version
sil = b'RIFF' + struct.pack('<I', 36 + 220) + b'WAVEfmt ' + struct.pack('<IHHIIHH', 16, 1, 1, 22050, 22050, 1, 8) + b'data' + struct.pack('<I', 220) + b'\x80' * 220
for i in range(62): standin('Se%02d.wav' % i, lambda: sil)
sk = os.path.join(P, 'suikoden_tendou_pc_translation', 'orig')
standin('KoeiCDA.dll', lambda: rd(os.path.join(sk, 'KOEICDA.DLL'))); standin('KoeiDSnd.dll', lambda: rd(os.path.join(sk, 'KOEIDSND.DLL')))
d = rd(os.path.join(G, 'KOEICDA.DLL')); assert d.count(b'WINMM.dll') == 1; put('KOEICDA.DLL', d.replace(b'WINMM.dll', b'CK4MM.dll'))
m = os.path.join(G, 'MUSIC'); os.makedirs(m, exist_ok=True)
od = os.path.join(ROOT, 'original'); img = next(os.path.join(od, f) for f in os.listdir(od) if f.endswith('.img')); ccd = img[:-3] + 'CCD'
st = {int(n): int(l) for n, l in re.findall(r'\[TRACK (\d+)\]\s+MODE=0\s+(?:INDEX 0=\d+\s+)?INDEX 1=(\d+)', open(ccd).read())}
end = os.path.getsize(img) // 2352
with open(img, 'rb') as f:
    for n in sorted(st):
        a, b = st[n] - 150, st.get(n + 1, end + 150) - 150          # 2 s pregap in front, as ck4mm.c expects
        p = os.path.join(m, 'TRACK%02d.BIN' % n)
        if not os.path.exists(p) or os.path.getsize(p) != (b - a) * 2352:
            f.seek(a * 2352); open(p, 'wb').write(f.read((b - a) * 2352))
print(len(st), 'tracks;', len(fake), 'stand-ins:', ' '.join(x for x in fake if not x.startswith('Se')), '+ sounds')
