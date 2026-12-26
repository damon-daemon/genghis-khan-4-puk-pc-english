"""Build build/KOEIDSND.DLL (hook) and build/CK4EN.PAK (diffs of the changed data files).
--fresh: ignore the kept help build and diffs (use it for a release)."""
import os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ck4pak, fontgen, gfx, hlp, memo, msgfile, patchgen, paths, scedat, tl


def main():
    recs, done, errs = tl.english_blocks(tl.load_blocks())
    helps, herrs = memo.memo('help', memo.files('tools/*.py', 'tl/h*.txt', 'tl/gfx.txt', 'orig/*'), hlp.build)
    if errs + herrs:
        sys.exit('\n'.join(errs + herrs))
    for n, b in helps:
        open(os.path.join(paths.BUILD, n), 'wb').write(b)          # for the viewer test (dump/hlp/help.sh)
    print('%d message segments' % done)
    fontgen.main()
    patchgen.main()
    subprocess.run([os.path.join(paths.HOOK, 'build.sh')], check=True)
    ck4pak.make(os.path.join(paths.BUILD, paths.PAK_NAME), [(msgfile.NAME, msgfile.build(recs))] + scedat.apply() + gfx.build() + helps)


if __name__ == '__main__':
    main()
