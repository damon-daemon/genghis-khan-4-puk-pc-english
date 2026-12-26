"""Results of slow build steps kept in build/cache/ (one file a step), used again while the key fits. build.py --fresh ignores them."""
import glob, hashlib, os, pickle, sys
import paths


def files(*pats):
    """hash of the names and contents of the files that fit"""
    h = hashlib.sha1(sys.version.encode())
    for f in sorted({f for p in pats for f in glob.glob(os.path.join(paths.ROOT, p)) if os.path.isfile(f)}):
        b = open(f, 'rb').read(); h.update(('%s %d ' % (f, len(b))).encode()); h.update(b)
    return h.digest()


def memo(name, key, make):
    f = os.path.join(paths.BUILD, 'cache', name)
    if '--fresh' not in sys.argv and os.path.exists(f):
        k, v = pickle.load(open(f, 'rb'))
        if k == key: return v
    v = make(); os.makedirs(os.path.dirname(f), exist_ok=True)
    pickle.dump((key, v), open(f + '.new', 'wb')); os.replace(f + '.new', f)
    return v
