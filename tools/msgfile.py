"""MESSAGE.CK: 12 message blocks (Koei message script), same bytecode as the PS1 version.

File: block b at the u32 file offset TABLE[b] (in the EXE at 0x5dfd20). Block = u16 count, count u16 offsets (block-relative),
records. Message id = block * 1000 + index (lookup 0x4a7e30); the whole file is in memory, C calls and J jumps reach any block.

Record = segments, each ending in 05 05 05. Interpreter 0x4a7fa0 (text loop), 0x4a8250 (control), 0x4a7d30 (commands):
  01 'I' cond      if cond false skip to after the next 05 05 05, else print the segment and end
  01 'S' expr      skip expr segments
  01 'C' u16       call message id          01 'J' u16   jump to message id          01 'F'   (no operand)
  02 ...           expression printed as text (names, numbers)
  1b x             ESC: H = half-width kana shown as hiragana (default), K = katakana, k = as they are, W / C = passed on
  08 09 0a         passed on (0a = newline)
  0xa6-0xdf        half-width kana -> full-width; other bytes >= 0x20: SJIS (2 bytes) / ASCII
cond := cmp (06 ('&'|'|') cmp)* ; cmp := expr [04 op expr] (op = ! = < > { }) ; expr := term (03 op term)*
term := 02 v args(v) | ('%'|digit) digit* ; args per var: see ARGS.
The printed text of a message is cut at 254 bytes (0x4a814c; buffer 0x723bf8).

The English file has a format of its own (u16 offsets are too small), read by msg_seek() in hook/text.c:
  "CK4E" u32 block count, u32 file offset of each block; block = u32 count, count u32 file offsets of the records.
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths

NAME = 'MESSAGE.CK'
MAGIC = b'CK4E'
TABLE = (0, 0x585c, 0xc6a9, 0x1442f, 0x19da5, 0x210da, 0x2a7f8, 0x3322d, 0x3d2b9, 0x463a4, 0x4ee56, 0x582ba)
NBLK = len(TABLE)

# argument kinds per variable (jump table 0x4aa3d4): r = "02 nn" (2 bytes), e = expression
ARGS = {v: '' for v in range(0x1e)}
for _k, _vs in (('', '3c 7c 7d'), ('e', '7a 7b 91'), ('re', '46 6e 6f 70 74 75 78 84'),
                ('rr', '27 28 29 2a 2b 2c 2d 2e 2f 30 31 32 33 3a 3b 5a 5b 5c 61 62 63 7f 80 82 83 93 94 95 96')):
    for _v in _vs.split():
        ARGS[int(_v, 16)] = _k
for _v in range(0x1e, 0x97):
    ARGS.setdefault(_v, 'r')
ARGS[0x97], ARGS[0x98] = '', 'r'        # new in the PC version (0x4aa2e2, 0x4aa35e)
END = b'\x05\x05\x05'

# mistakes in Koei's data: {(block, index): (old, new)}
FIX = {
    # "father of {02840201}": the expression after 02 84 is missing (the game shows an error box); elsewhere it counts from 1
    (7, 558): (b'\x02\x84\x02\x01\xc4', b'\x02\x84\x02\x01%1\xc4'),
    (11, 172): (END + b'\0', END),
}


def blocks(d=None):
    d = d if d is not None else open(paths.orig(NAME), 'rb').read()
    ends = TABLE[1:] + (len(d),)
    return [d[a:b] for a, b in zip(TABLE, ends)]


def records(blk):
    n = struct.unpack_from('<H', blk, 0)[0]
    offs = struct.unpack_from('<%dH' % n, blk, 2)
    ends = list(offs[1:]) + [len(blk)]
    return [blk[a:b] for a, b in zip(offs, ends)]


def load():
    """Japanese record lists, mistakes fixed."""
    out = [records(b) for b in blocks()]
    for (b, i), (old, new) in FIX.items():
        assert out[b][i].count(old) == 1
        out[b][i] = out[b][i].replace(old, new)
    return out


class ParseError(Exception):
    pass


class Parser:
    """Splits a record into tokens: ('t', bytes) text, ('c', bytes) code (kept verbatim)."""

    def __init__(self, b):
        self.b, self.i = b, 0

    def peek(self, k=0):
        return self.b[self.i + k] if self.i + k < len(self.b) else None

    def take(self, n=1):
        s = self.b[self.i:self.i + n]
        if len(s) < n:
            raise ParseError('eof at %#x' % self.i)
        self.i += n
        return s

    def term(self):
        c = self.peek()
        if c == 2:
            v = self.take(2)[1]
            for k in ARGS.get(v, ''):
                if k == 'e':
                    self.expr()
                elif self.peek() != 2:
                    raise ParseError('arg at %#x' % self.i)
                else:
                    self.take(2)
        elif c == 0x25 or (c is not None and 0x30 <= c <= 0x39):
            self.take()
            k = 0
            while k < 10 and self.peek() is not None and 0x30 <= self.peek() <= 0x39:
                self.take(); k += 1
        else:
            raise ParseError('term %r at %#x' % (c, self.i))

    def expr(self):
        self.term()
        while self.peek() == 3:
            self.take(2)
            self.term()

    def cmp(self):
        self.expr()
        if self.peek() == 4:
            self.take(2)
            self.expr()

    def cond(self):
        self.cmp()
        while self.peek() == 6:
            self.take(2)
            self.cmp()

    def tokens(self):
        out, txt = [], bytearray()

        def code(start):
            if txt:
                out.append(('t', bytes(txt))); txt.clear()
            out.append(('c', self.b[start:self.i]))

        while self.i < len(self.b):
            s, c = self.i, self.b[self.i]
            if c == 5 and self.b[self.i:self.i + 3] == END:
                self.i += 3; code(s)
            elif c == 1:
                op = self.take(2)[1]
                if op == 0x49:
                    self.cond()
                elif op == 0x53:
                    self.expr()
                elif op in (0x43, 0x4a):
                    self.take(2)
                elif op == 0x46:
                    pass
                else:
                    raise ParseError('cmd %02x at %#x' % (op, s))
                code(s)
            elif c == 2:
                self.expr(); code(s)
            elif c == 0x1b:
                self.take(2); code(s)
            elif c in (8, 9, 0x0a):
                self.i += 1; code(s)
            elif c < 0x20:
                raise ParseError('ctl %02x at %#x' % (c, s))
            elif 0x81 <= c <= 0x9f or 0xe0 <= c <= 0xfc:
                txt += self.take(2)
            else:
                txt += self.take()
        if txt:
            out.append(('t', bytes(txt)))
        return out


def build(blocks):
    """Record lists -> our MESSAGE.CK."""
    pos = 8 + 4 * len(blocks)
    tabs, body = [], bytearray()
    for recs in blocks:
        tabs.append(pos + len(body))
        at = tabs[-1] + 4 + 4 * len(recs)
        offs = []
        for r in recs:
            offs.append(at); at += len(r)
        body += struct.pack('<I%dI' % len(recs), len(recs), *offs) + b''.join(recs)
    return MAGIC + struct.pack('<I%dI' % len(blocks), len(blocks), *tabs) + bytes(body)


def read(d):
    """Our MESSAGE.CK -> record lists (check of build())."""
    assert d[:4] == MAGIC
    tabs = struct.unpack_from('<%dI' % struct.unpack_from('<I', d, 4)[0], d, 8)
    out = []
    for t, end in zip(tabs, tabs[1:] + (len(d),)):
        n = struct.unpack_from('<I', d, t)[0]
        o = struct.unpack_from('<%dI' % n, d, t + 4)
        out.append([d[a:b] for a, b in zip(o, o[1:] + (end,))])
    return out


def show(tokens):
    """Readable form for notes/dumps (not used for building)."""
    s = ''
    for k, v in tokens:
        if k == 't':
            s += v.decode('cp932', 'replace')
        elif v == b'\n':
            s += '\\n'
        else:
            s += '{' + v.hex() + '}'
    return s


if __name__ == '__main__':
    bad = total = 0
    blks = load()
    for bi, recs in enumerate(blks):
        for ri, r in enumerate(recs):
            total += 1
            try:
                t = Parser(r).tokens()
                assert b''.join(v for _, v in t) == r
            except (ParseError, AssertionError) as e:
                bad += 1
                print('raw: %d.%d %s' % (bi, ri, e), file=sys.stderr)
                continue
            if len(sys.argv) > 1 and sys.argv[1] == 'dump':
                print('%d.%d %s' % (bi, ri, show(t)))
    assert read(build(blks)) == blks
    print('records %d, not parsed (kept as they are) %d; build / read back ok' % (total, bad), file=sys.stderr)
