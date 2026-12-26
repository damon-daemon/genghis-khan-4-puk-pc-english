"""Install the build into a game folder (or --restore it): KOEIDSND.DLL -> KOEIDSNJ.DLL, then ours + CK4EN.PAK.

usage: install.py [FOLDER, default dump/test/game] [--log] | install.py FOLDER --restore"""
import hashlib, os, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths

j = os.path.join


def main():
    d = next((a for a in sys.argv[1:] if not a.startswith('--')), paths.TEST_GAME)
    real, kept = j(d, 'KOEIDSND.DLL'), j(d, 'KOEIDSNJ.DLL')
    clean = hashlib.sha1(open(paths.orig('KOEIDSND.DLL'), 'rb').read()).hexdigest()
    if not os.path.exists(kept):
        if hashlib.sha1(open(real, 'rb').read()).hexdigest() != clean:
            sys.exit('KOEIDSND.DLL is not the original')
        if '--restore' in sys.argv:
            return print('nothing installed')
        os.rename(real, kept)
    if '--restore' in sys.argv:
        os.replace(kept, real)
        for f in (paths.PAK_NAME, 'TEXTLOG.TXT'):
            if os.path.exists(j(d, f)):
                os.remove(j(d, f))
        shutil.rmtree(j(d, 'english'), ignore_errors=True)
        return print('restored')
    shutil.copyfile(j(paths.BUILD, 'KOEIDSND.DLL'), real)
    shutil.copyfile(j(paths.BUILD, paths.PAK_NAME), j(d, paths.PAK_NAME))
    if '--log' in sys.argv:
        open(j(d, 'TEXTLOG.TXT'), 'w').close()
    print('installed in', d)


if __name__ == '__main__':
    main()
