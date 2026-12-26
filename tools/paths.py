"""Project folders. original*/ = the two disc images, cd*/ = their files, orig/ = expanded Power-Up Kit files (*.CK4 = the game's
*.CK), base/ = expanded base-game files the Power-Up Kit lacks (both: tools/setup.py), script/ = working text (Japanese),
build/ = output: all git-ignored. tl/ = our own English."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIG, BASE, BUILD, SCRIPT, TL, HOOK = (os.path.join(ROOT, d) for d in ('orig', 'base', 'build', 'script', 'tl', 'hook'))
CD, CD_BASE = os.path.join(ROOT, 'cd', 'files'), os.path.join(ROOT, 'cd_base', 'files')
EXE_NAME = 'CKW95.EXE'
PAK_NAME = 'CK4EN.PAK'
PS1 = os.path.expanduser('~/Projects/genghis_khan_4_translation')
TEST_GAME = os.path.join(ROOT, 'dump', 'test', 'game')


def orig(name):
    """Clean file by its name in the game folder."""
    n = name.upper()
    for p in (os.path.join(ORIG, n + '4' if n.endswith('.CK') else n), os.path.join(BASE, n)):
        if os.path.exists(p):
            return p
    raise FileNotFoundError('%s missing in orig/ and base/: run tools/setup.py first' % name)
