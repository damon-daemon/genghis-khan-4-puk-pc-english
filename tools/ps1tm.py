"""Reuse the English of our PS1 release (paths.PS1, only read).

A PC segment takes the English of a PS1 segment with the same Japanese: 1. exact text; 2. same text, tags compared by kind only;
3. loose: tags, punctuation, spaces, line breaks and katakana / hiragana ignored. Tags are lined up by kind and order and
renumbered. Several candidates: the most alike with its tags, then the one that follows the previous segment's match.
Entries already in tl/msg win; import adds only what is missing.

usage: ps1tm.py stats | import | left [min] [block]     (left: segments without English; with the most alike PS1 text if >= min, e.g. 0.8)"""
import collections, difflib, json, multiprocessing, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths, text, tl

# runs inside the PS1 project's tools/ (its own modules)
_DUMP = r'''
import json, sys
import text, tl
blocks = tl.load_blocks(); tls = tl.load_tls(); out = []
jps = {b: tl.jp_block(blocks, b) for b in range(len(blocks))}; tm = tl.memory(jps, tls)
for b, jp in jps.items():
    for k, toks in sorted(jp.items()):
        s = text.seg_str(toks)
        out.append([k[0], k[1], s, tls[b].get(k, tm.get(s))])
json.dump(out, sys.stdout)
'''
_TAG = re.compile(r'\{[^}]*\}')
_ENTAG = re.compile(r'\{(?:C\d+|02[0-9a-f]+)\}')


def ps1():
    r = subprocess.run([sys.executable, '-B', '-c', _DUMP], stdout=subprocess.PIPE, check=True,
                       cwd=os.path.join(paths.PS1, 'tools'))
    return json.loads(r.stdout)


def kind(t):
    """Call: its id (block 0 is the same in both versions) or C for others; expression: the variable."""
    return (t if int(t[2:-1]) < 191 else '{C}') if t.startswith('{C') else t[:5]


def shape(s, level):
    if level == 0:
        return s
    if level == 1:
        return _TAG.sub(lambda m: kind(m.group()), s)
    s = ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in _TAG.sub('', s))
    return re.sub(r'\\n|[\s　。、！？!?…‥・「」『』〜～ー]', '', s)


def retag(en, src, dst):
    """English with the tags of PS1 segment src -> tags of PC segment dst."""
    a, b, m = _TAG.findall(src), _TAG.findall(dst), collections.defaultdict(list)
    for op, i, j, k, _ in difflib.SequenceMatcher(None, [kind(t) for t in a], [kind(t) for t in b], False).get_opcodes():
        if op == 'equal':
            for x, y in zip(a[i:j], b[k:]):
                m[x].append(y)
    seen = collections.Counter()

    def sub(t):
        ys = m.get(t.group())
        if not ys:
            return t.group()
        seen[t.group()] += 1
        return ys[min(seen[t.group()], len(ys)) - 1]
    return _ENTAG.sub(sub, en)


def match():
    """{(id, n): (PC Japanese, PS1 row or None, English or None, level)}"""
    rows = ps1()
    idx = [collections.defaultdict(list) for _ in range(3)]
    for r, (mid, n, s, en) in enumerate(rows):
        if en is not None:
            for lv in range(3):
                k = shape(s, lv)
                if k:
                    idx[lv][k].append(r)
    prev, out = None, {}
    blocks = tl.load_blocks()
    for b in range(len(blocks)):
        for k, toks in sorted(tl.jp_block(blocks, b).items()):
            s = text.seg_str(toks)
            lv = next((v for v in range(3) if shape(s, v) in idx[v]), None)
            if lv is None:
                out[k] = (s, None, None, None); prev = None; continue
            like = lambda r: round(difflib.SequenceMatcher(None, rows[r][2], s, False).ratio(), 2)
            cand = idx[lv][shape(s, lv)]
            r = cand[0] if len(cand) == 1 else max(cand, key=lambda r: (like(r), prev is not None and r == prev + 1, rows[r][1] == k[1]))
            prev = r
            out[k] = (s, rows[r], retag(rows[r][3], rows[r][2], s), lv)
    return out, rows


CAND = []                              # left: [(letter counts, PS1 row)], shared with the workers by fork


def alike(job):
    """(PC Japanese, least) -> (ratio, PS1 row) of the most alike PS1 text, or (0, None)"""
    s, least = job
    t = shape(s, 2); c = collections.Counter(t); best = (0, None)
    for d, r in CAND:
        n = sum(c.values()) + sum(d.values())
        if n and 2 * sum((c & d).values()) / n > max(best[0], least):
            q = difflib.SequenceMatcher(None, t, shape(r[2], 2), False).ratio()
            if q > best[0]:
                best = (q, r)
    return best


def left(least, only=None):
    got, rows = match()
    done = {k for b, t in tl.load_tls().items() for k in t}
    todo = [(k, v[0]) for k, v in sorted(got.items()) if k not in done and only in (None, k[0] // 1000)]
    found = [(0, None)] * len(todo)
    if least:
        CAND[:] = [(collections.Counter(shape(r[2], 2)), r) for r in rows if r[3]]
        with multiprocessing.get_context('fork').Pool(min(8, os.cpu_count() or 1)) as pool:
            found = pool.map(alike, [(s, least) for _, s in todo], chunksize=16)
    for (k, s), best in zip(todo, found):
        print('@%d.%d\t%s' % (*k, s))
        if best[1] and best[0] >= least:
            print('#  %.2f PS1 %s\n#  %s' % (best[0], best[1][2], best[1][3]))


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else sys.exit(__doc__)
    if cmd == 'left':
        return left(float(sys.argv[2]) if len(sys.argv) > 2 else 0, int(sys.argv[3]) if len(sys.argv) > 3 else None)
    got, _ = match()
    blocks = tl.load_blocks()
    tot = hit = 0
    lvs = collections.Counter()
    for b in range(len(blocks)):
        recs, h, bad = tl.parse_tl(tl.tl_path(b)), 0, 0
        jp = tl.jp_block(blocks, b)
        for k, toks in jp.items():
            s, row, en, lv = got[k]
            if en is None:
                continue
            e = text.check(toks, en)
            if e:
                bad += 1
                if k not in recs:
                    print('@%d.%d: %s\n   PC  %s\n   PS1 %s\n   %s' % (*k, '; '.join(e), s, row[2], row[3]))
                continue
            h += 1; lvs[lv] += 1
            recs.setdefault(k, en)
        if cmd == 'import' and recs:
            tl.write_tl(b, recs)
        print('block %02d: %4d / %4d%s' % (b, h, len(jp), '  (%d rejected)' % bad if bad else ''))
        tot += len(jp); hit += h
    print('total: %d / %d segments from the PS1 release (exact %d, other tags %d, loose %d)' % (hit, tot, lvs[0], lvs[1], lvs[2]))


if __name__ == '__main__':
    main()
