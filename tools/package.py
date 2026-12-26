"""Package a release: release/<Name>_v<version>.zip with KOEIDSND.DLL, CK4EN.PAK and README_EN.txt.

usage: .venv/bin/python tools/package.py 0.9.0

Run tools/build.py --fresh first. README_EN.txt is generated from README.md (the notices, "What's translated", "Installing",
"Known issues", "Credits"). No Koei files are packaged: KOEIDSND.DLL is our own code, CK4EN.PAK holds diffs against the
game's data files (applied by the DLL in the player's game folder, after checking the originals)."""
import os, re, sys, textwrap, time, zipfile, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ck4pak, paths

TITLE = 'Genghis Khan IV: Aoki Ookami to Shiroki Mejika with Power-Up Kit (Windows 95) - English Translation'
ZIP_NAME = 'Genghis_Khan_IV_PUK_PC_English'


def section(md, name):
    m = re.search(r'^## %s\n(.*?)(?=^## |\Z)' % re.escape(name), md, re.S | re.M)
    if not m:
        sys.exit('README.md has no section "%s"' % name)
    return m.group(1).strip()


def plain(text):
    """Markdown -> readable plain text (bold, code, links, quotes, sub-headings)."""
    text = re.sub(r'^> ?', '', text, flags=re.M)
    text = re.sub(r'^### (.+)$', r'-- \1 --', text, flags=re.M)
    text = re.sub(r'\*\*(.+?)\*\*', r'\1', text, flags=re.S)
    text = re.sub(r'(?<!\w)\*(\S.*?)\*(?!\w)', r'\1', text)
    text = re.sub(r'`([^`]*)`', r'\1', text)
    return re.sub(r'\[([^\]]+)\]\((http[^)]+)\)', r'\1 (\2)', text)


def main():
    if len(sys.argv) != 2 or not re.fullmatch(r'\d+\.\d+\.\d+', sys.argv[1]):
        sys.exit('usage: tools/package.py VERSION   (e.g. 0.9.0)')
    version = sys.argv[1]
    dll, pack = (os.path.join(paths.BUILD, f) for f in ('KOEIDSND.DLL', paths.PAK_NAME))
    for p in (dll, pack):
        if not os.path.exists(p):
            sys.exit('missing %s (run tools/build.py first)' % p)
    if open(dll, 'rb').read() == open(paths.orig('KOEIDSND.DLL'), 'rb').read():
        sys.exit('build/KOEIDSND.DLL is the game\'s own file')
    for name, osz, ocrc, *_ in ck4pak.read(pack):             # the pack was made against these orig/ files
        old = open(paths.orig(name), 'rb').read()
        if (len(old), zlib.crc32(old)) != (osz, ocrc):
            sys.exit('%s entry %s does not match orig/ (rebuild)' % (paths.PAK_NAME, name))

    md = open(os.path.join(paths.ROOT, 'README.md'), encoding='utf-8').read()
    out = [TITLE, 'Version ' + version, '=' * len(TITLE), '']
    for note in re.findall(r'(?:^>.*\n)+', md, re.M):
        out += [textwrap.fill(' '.join(plain(note).split()), 78), '']
    for name in ("What's translated", 'Installing (players)', 'Known issues', 'Credits'):
        out += [name, '-' * len(name), '', plain(section(md, name)), '']
    text = '\ufeff' + '\n'.join(out)                         # BOM: old Notepads then read the macrons right

    os.makedirs(os.path.join(paths.ROOT, 'release'), exist_ok=True)
    zpath = os.path.join(paths.ROOT, 'release', '%s_v%s.zip' % (ZIP_NAME, version))
    with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED) as z:
        z.write(dll, 'KOEIDSND.DLL')
        z.write(pack, paths.PAK_NAME)
        info = zipfile.ZipInfo('README_EN.txt', time.localtime()[:6])
        info.external_attr, info.compress_type = 0o644 << 16, zipfile.ZIP_DEFLATED
        z.writestr(info, text.replace('\n', '\r\n'))
    print(zpath)


if __name__ == '__main__':
    main()
