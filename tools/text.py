"""MESSAGE.CK records <-> translation segments, English encoding.

A record (msgfile.Parser tokens) is a chain of structural codes (05 05 05 ends, 01 I/S/J/F) and segments: maximal runs of text and
inline codes (02 expressions = names / numbers, 01 C calls, ESC, 0a) that hold at least one text token. The English replaces a whole
segment; the structure is kept.

English syntax (tl/msg/NN.txt, see tl.py):
  {C6}  {C6005}       call message id 6 / 6005: must be in the Japanese segment
  {021e0203}          expression from the Japanese segment (hex as shown), e.g. a person's name
  \\n                  forced line break; \\p page break of the PS1 version (= line break here: the boxes grow, they do not page);
  \\s                  a space kept at a segment edge
  ~                   (whole segment) empty
Nothing is wrapped here: our DLL wraps words at the box width while the game runs (hook/text.c).
"""
import os, re, struct, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import msgfile

STRUCT = (0x49, 0x53, 0x4a, 0x46)      # 01 I / S / J / F: segment boundaries (with 05 05 05)
PRINT_MAX = 254                        # printed bytes of a message (0x4a814c)
EXPR_B, CALL_B = 12, 6                 # guessed printed size of a name / a call
_TOK = re.compile(r'\{C(\d+)\}|\{(02[0-9a-f]+)\}')


def kana(s, kata):
    """Half-width kana -> full-width hiragana (game default) or katakana (after ESC K)."""
    out = ''
    for ch in s:
        if 'ｦ' <= ch <= 'ﾟ':
            ch = unicodedata.normalize('NFKC', ch)
            if not kata and 'ァ' <= ch <= 'ヶ':
                ch = chr(ord(ch) - 0x60)
        out += ch
    # NFKC leaves dakuten as separate marks after kana: compose them
    return unicodedata.normalize('NFC', out.replace('゛', '゙').replace('゜', '゚'))


def is_struct(v):
    return v[:3] == msgfile.END or (v[:1] == b'\x01' and v[1] in STRUCT)


def items(rec):
    """Record -> [('code', bytes) | ('seg', [tokens])]; None if the record does not parse."""
    try:
        toks = msgfile.Parser(rec).tokens()
    except msgfile.ParseError:
        return None
    out, run = [], []

    def flush():
        if any(k == 't' for k, _ in run):
            out.append(('seg', list(run)))
        else:
            out.extend(('code', v) for _, v in run)
        run.clear()
    for k, v in toks:
        if k == 'c' and is_struct(v):
            flush()
            out.append(('code', v))
        else:
            run.append((k, v))
    flush()
    return out


def join(its):
    return b''.join(v if k == 'code' else b''.join(x for _, x in v) for k, v in its)


def inline(tokens):
    """The {C..}/{02..} tags a segment offers (list, with repeats)."""
    out = []
    for k, v in tokens:
        if k == 'c' and v[:2] == b'\x01\x43':
            out.append('{C%d}' % struct.unpack_from('<H', v, 2)[0])
        elif k == 'c' and v[:1] == b'\x02':
            out.append('{%s}' % v.hex())
    return out


def seg_str(tokens):
    """Readable Japanese of a segment (calls as {C..})."""
    s, kata = '', False
    for k, v in tokens:
        if k == 't':
            s += kana(v.decode('cp932', 'replace'), kata)
        elif v == b'\n':
            s += '\\n'
        elif v[:2] == b'\x01\x43':
            s += '{C%d}' % struct.unpack_from('<H', v, 2)[0]
        elif v[:1] == b'\x1b':
            kata = v[1:2] == b'K' or (kata and v[1:2] not in b'H')
            if v[1:2] == b'k':
                s += '{reading:}'
        else:
            s += '{%s}' % v.hex()
    return s


def segments(rec):
    """[tokens] of every segment of a record ([] if unparseable)."""
    return [v for k, v in items(rec) or [] if k == 'seg']


def encode(en):
    """English segment -> segment bytes (after check())."""
    if en == '~':
        return b''
    s = en.replace('\\s', '\0').replace('\\p', '\n').replace('\\n', '\n')
    s = re.sub(r' *\n *', '\n', s).replace('\0', ' ')
    out, pos = bytearray(), 0
    for m in _TOK.finditer(s):
        out += s[pos:m.start()].encode('ascii')
        out += b'\x01C' + struct.pack('<H', int(m.group(1))) if m.group(1) else bytes.fromhex(m.group(2))
        pos = m.end()
    return bytes(out + s[pos:].encode('ascii'))


def expanded(en):
    """Rough printed size in bytes (names and calls guessed)."""
    n = sum(CALL_B if m.group(1) else EXPR_B for m in _TOK.finditer(en))
    return n + len(_TOK.sub('', en).replace('\\n', 'n').replace('\\p', 'n').replace('\\s', ' '))


def check(tokens, en):
    """Errors of one English segment against its Japanese tokens."""
    if en == '~':
        return []
    errs = []
    plain = _TOK.sub('', en).replace('\\n', '').replace('\\p', '').replace('\\s', '')
    bad = sorted(set(c for c in plain if not (' ' <= c <= '~') or c in '{}\\'))
    if bad:
        errs.append('characters not allowed: %s' % ''.join(bad))
    have = inline(tokens)
    for t in set(m.group() for m in _TOK.finditer(en)):
        n = len(re.findall(re.escape(t), en))
        if n > have.count(t):
            errs.append('%s used %d times, Japanese has %d' % (t, n, have.count(t)))
    if '\n' in en or '\\n\\n' in en:
        errs.append('use \\p for a page break')
    return errs
