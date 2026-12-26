/* Text engine patches: proportional Latin font, word wrap, our message index.

   All bitmap text goes through putc 0x48c500 (one byte at a time; string loop 0x48c3e0): two bytes = a 16x16 glyph, x += 16; one
   byte = an 8x16 glyph from 0x48ba20(ch, buf) (16 rows, bit 7 = left, TextOutA at 0x48ba8a), x += 8 at 0x48c592. Here ' '..'~'
   come from our font and x += ADV[ch] + 1: the game draws everything bold (0x48bb40, flag 0x5dd6e4 = 1).
   Boxes: 0x4e7630(src, dst, columns) breaks the lines (columns of 8 px, anywhere in a word), 0x4e75e0 gives the longest line in
   columns, 0x4e7610 counts the lines; the box is made from these numbers. build/font.h: tools/fontgen.py.

   Every patch checks the FNV-1a hash of the bytes it replaces (no Koei bytes stored here). */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef int BOOL;
#define WINAPI __stdcall
__declspec(dllimport) BOOL WINAPI VirtualProtect(void *, u32, u32, u32 *);
#include "font.h"            /* FONT[256][16], HAVE[256], ADV[256] */

int text_ok, text_bad;
void hook_note(const char *s, u32 a, u32 b);

static u32 fnv(const u8 *p, u32 n)
{
    u32 h = 0x811c9dc5u;
    while (n--) h = (h ^ *p++) * 16777619u;
    return h;
}
static void put32(u8 *p, u32 v) { p[0] = (u8)v; p[1] = (u8)(v >> 8); p[2] = (u8)(v >> 16); p[3] = (u8)(v >> 24); }

static void patch(u32 va, u32 len, u32 check, const u8 *new)
{
    u8 *at = (u8 *)va;
    u32 old;
    if (fnv(at, len) != check) { text_bad++; hook_note("text patch bad at / hash", va, fnv(at, len)); return; }
    VirtualProtect(at, len, 0x40, &old);
    for (u32 k = 0; k < len; k++) at[k] = new[k];
    VirtualProtect(at, len, old, &old);
    text_ok++;
}
/* E9 rel32 to target, rest of len filled with nop. */
static void jump(u32 va, u32 len, u32 check, const void *target)
{
    u8 b[16];
    b[0] = 0xe9;
    put32(b + 1, (u32)target - (va + 5));
    for (u32 k = 5; k < len; k++) b[k] = 0x90;
    patch(va, len, check, b);
}

/* ---- font */
#define BOLD (*(u8 *)0x5dd6e4 != 0)

/* 1 = drawn from our font. Bold ors every row with itself << 1: the glyph starts one px further right, or bit 7 is lost. */
int __cdecl half_glyph(int ch, u8 *buf)
{
    if (!HAVE[ch & 255]) return 0;
    for (int y = 0; y < 16; y++) buf[y] = FONT[ch & 255][y] >> BOLD;
    return 1;
}
int __cdecl half_adv(int ch) { return HAVE[ch & 255] ? ADV[ch & 255] + BOLD : 8; }

void glyph_stub(void);       /* in 0x48ba20: 2 saved registers, return address, ch, buf */
void adv_stub(void);         /* in 0x48c500: edi, esi, return address, &x, &y, ch; esi = &x */
__asm__(
    ".globl _glyph_stub\n_glyph_stub:\n"
    "    pushl 0x10(%esp)\n"
    "    pushl 0x10(%esp)\n"
    "    call _half_glyph\n"
    "    addl $8, %esp\n"
    "    testl %eax, %eax\n"
    "    je 1f\n"
    "    popl %ebx\n"
    "    popl %ecx\n"
    "    ret $8\n"
    "1:  movl 0x6ecb24, %edx\n"
    "    pushl $0x48ba90\n"
    "    ret\n"
    ".globl _adv_stub\n_adv_stub:\n"
    "    pushl 0x14(%esp)\n"
    "    call _half_adv\n"
    "    addl $4, %esp\n"
    "    addl %eax, (%esi)\n"
    "    popl %edi\n"
    "    popl %esi\n"
    "    ret $12\n");

/* ---- lines */
static int lead(u8 c) { return (c >= 0x81 && c <= 0x9f) || (c >= 0xe0 && c <= 0xfc); }

/* px of the n bytes at s */
static int px(const u8 *s, int n)
{
    int w = 0;
    for (int i = 0; i < n; i++)
        if (lead(s[i]) && i + 1 < n) w += 16, i++;
        else if (s[i] >= ' ') w += half_adv(s[i]);
    return w;
}

/* "In North Sea, .." -> "In the North Sea, ..": the region of a battle can be a sea. Only regions called .. Sea, .. Ocean, Bay .. */
static const u8 *sea_article(const u8 *s, u8 *b, int size)
{
    int c = 3, n = 0;
    if (s[0] != 'I' || s[1] != 'n' || s[2] != ' ') return s;
    while (s[c] && s[c] != ',' && s[c] != '\n' && c < 24) c++;
    if (s[c] != ',' || c < 7) return s;
    if (!(s[c-4] == ' ' && s[c-3] == 'S' && s[c-2] == 'e' && s[c-1] == 'a') && !(s[c-3] == 'e' && s[c-2] == 'a' && s[c-1] == 'n' && s[c-4] == 'c')
        && !(s[3] == 'B' && s[4] == 'a' && s[5] == 'y' && s[6] == ' ')) return s;
    while (s[n]) n++;
    if (n + 5 > size || (s[3] == 't' && s[4] == 'h' && s[5] == 'e')) return s;
    for (int i = 0; i < 3; i++) b[i] = s[i];
    b[3] = 't'; b[4] = 'h'; b[5] = 'e'; b[6] = ' ';
    for (int i = 3; i <= n; i++) b[i + 4] = s[i];
    return b;
}

/* "in Balkans", "Latin Empire and Rus have .." -> "in the Balkans", "The Latin Empire and Rus have ..": the few names that need an
   article. Only after a small word that is no article or pronoun, or at the start of a sentence. s itself when nothing changes. */
static int same(const u8 *s, const char *w) { int n = 0; while (w[n]) { if (s[n] != (u8)w[n]) return 0; n++; } return n; }
static const u8 *name_article(const u8 *s, u8 *b, int size)
{
    static const char *const names[] = { "Balkans", "Philippines", "Latin Empire", "Timurid Empire" };
    static const char *const no[] = { "the", "this", "our", "your", "my", "his", "her", "their", "a" };
    int i = 0, o = 0, changed = 0;
    while (s[i]) {
        int n = 0, add = 0;
        if (o + 24 > size) return s;
        if (!i || s[i-1] == ' ' || s[i-1] == '\n')
            for (int k = 0; k < 4 && !n; k++) n = same(s + i, names[k]);
        if (n && !(s[i+n] >= 'a' && s[i+n] <= 'z')) {
            int e = i, a;
            while (e && (s[e-1] == ' ' || s[e-1] == '\n')) e--;
            for (a = e; a && s[a-1] != ' ' && s[a-1] != '\n'; a--) ;
            if (!e || s[e-1] == '.' || s[e-1] == '!' || s[e-1] == '?') add = s[i+n] == ' ' && s[i+n+1] >= 'a' && s[i+n+1] <= 'z' ? 'T' : 0;
            else if ((s[a] >= 'a' && s[a] <= 'z' && s[e-1] >= 'a' && s[e-1] <= 'z') || (e - a == 2 && s[a] == 'I' && s[a+1] == 'n')) {
                add = 't';
                for (int k = 0; k < 9; k++) if (same(s + a, no[k]) == e - a) add = 0;
            }
        }
        if (add) { b[o++] = (u8)add; b[o++] = 'h'; b[o++] = 'e'; b[o++] = ' '; changed = 1; }
        do b[o++] = s[i++]; while (--n > 0);
    }
    b[o] = 0;
    return changed ? b : s;
}

/* both, in place; s has room for size bytes. A text that would get too long stays as it is. */
void __cdecl articles(u8 *s, int size)
{
    u8 a[256], b[256];
    const u8 *t = s;
    int n = 0;
    if (size > (int)sizeof a) size = sizeof a;
    while (s[n]) n++;
    if (n >= size) return;
    t = sea_article(t, a, size);
    t = name_article(t, b, size);
    if (t != s) for (n = 0; (s[n] = t[n]); n++) ;
}

/* 0x4e7630: src -> dst with line breaks, at most cols * 8 px a line. dst has room for 2 * strlen(src) bytes: every break takes
   the place of a space or follows at least one character. */
void __cdecl wrap(const u8 *s, u8 *d, int cols)
{
    int room = cols * 8, x = 0;
    while (*s) {
        int n = 0, sp = 0, w;
        if (*s == '\n') { *d++ = *s++; x = 0; continue; }
        while (s[sp] == ' ') sp++;
        while (s[sp + n] && s[sp + n] != ' ' && s[sp + n] != '\n') {
            int two = lead(s[sp + n]) && s[sp + n + 1];
            if (two && n) break;                              /* Japanese: every character is a word */
            n += two ? 2 : 1;
            if (two) break;
        }
        w = px(s + sp, n);
        if (x && n && x + sp * half_adv(' ') + w > room) { *d++ = '\n'; x = 0; s += sp; }
        else for (; sp; sp--) { *d++ = *s++; x += half_adv(' '); }
        while (n) {                                           /* a word wider than the box breaks anywhere */
            int k = lead(*s) && n > 1 ? 2 : 1, cw = px(s, k);
            if (x && x + cw > room) { *d++ = '\n'; x = 0; }
            x += cw; n -= k;
            while (k--) *d++ = *s++;
        }
    }
    *d = 0;
}

/* 0x4e75e0: longest line in columns of 8 px */
int __cdecl columns(const u8 *s)
{
    int best = 0;
    for (;;) {
        int n = 0, w;
        while (s[n] && s[n] != '\n') n++;
        w = px(s, n);
        if (w > best) best = w;
        if (!s[n]) return (best + 7) >> 3;
        s += n + 1;
    }
}

/* ---- windows that draw with GDI (fixed font, a letter = 1 column, kanji = 2) */

/* Break the lines of s at cols columns in place: a space becomes a line break, the length stays. */
static void break_lines(char *s, int cols)
{
    int x = 0, sp = -1;
    for (int i = 0; s[i]; i++) {
        if (s[i] == '\n') { x = 0; sp = -1; continue; }
        if (s[i] == ' ') sp = i;
        if (++x > cols && sp >= 0) { s[sp] = '\n'; x = i - sp; sp = -1; }
    }
}
/* lines a static control with word wrap makes of s */
static int count_lines(const char *s, int cols)
{
    int n = 1, x = 0, sp = -1;
    for (int i = 0; s[i]; i++) {
        if (s[i] == '\n') { n++; x = 0; sp = -1; continue; }
        if (s[i] == ' ') sp = i;
        if (++x > cols) { n++; x = sp >= 0 ? i - sp : 1; sp = -1; }
    }
    return n;
}

/* 0x4ae220(this, CString *, RECT *) measures the text (DrawText, DT_CALCRECT); the same CString is drawn later. Two callers: the
   message window (information, question) and the callout with an arrow on the map. */
typedef int (__attribute__((thiscall)) *measure_fn)(void *, char **, void *);
static int __attribute__((thiscall)) measure_window(void *self, char **str, void *rect)
{
    break_lines(*str, 56);
    return ((measure_fn)0x4ae220)(self, str, rect);
}
static int __attribute__((thiscall)) measure_callout(void *self, char **str, void *rect)
{
    break_lines(*str, 36);
    return ((measure_fn)0x4ae220)(self, str, rect);
}
/* event picture dialogs 215 and 761: the text field (187 / 338 dialog units at 9 pt) is made as high as the number of lines */
static int __cdecl lines_215(const char *s) { return count_lines(s, 44); }
static int __cdecl lines_761(const char *s) { return count_lines(s, 82); }
/* dialogs 0x4520d0: sized by the longest line (GDI font 8x16) and the number of lines (0x4e7610, called next) */
static int __cdecl fixed_columns(char *s)
{
    int best = 0, x = 0;
    if ((u32)s < 0x5a8000u || (u32)s >= 0x5d8000u) break_lines(s, 56);      /* not a constant in .rdata */
    for (; *s; s++) if (*s == '\n') x = 0; else if (++x > best) best = x;
    return best;
}

/* ---- messages: 0x4a7e30(id) sets the read position 0x723efc to the record. Our MESSAGE.CK ("CK4E", tools/msgfile.py) has 32-bit
   offsets; the Japanese file (if ours is not there) is read with the game's own table 0x5dfd20. */
#define MSG_BUF   (*(u8 **)0x723fac)
#define MSG_POS   (*(u32 *)0x723efc)
#define MSG_BLOCK (*(u32 *)0x5dfd50)
#define MSG_ERROR (*(u32 *)0x723f94)
#define MSG_TABLE ((const u32 *)0x5dfd20)
static u32 rd16(const u8 *p) { return p[0] | p[1] << 8; }
static u32 rd32(const u8 *p) { return rd16(p) | rd16(p + 2) << 16; }

void __cdecl msg_seek(u32 id)
{
    const u8 *f = MSG_BUF, *t;
    u32 b = id / 1000, i = id % 1000;
    MSG_BLOCK = b;
    if (rd32(f) == 0x45344b43u) {
        if (b < rd32(f + 4) && i < rd32(t = f + rd32(f + 8 + 4 * b))) { MSG_POS = rd32(t + 4 + 4 * i); return; }
    } else if (b < 12 && i < rd16(t = f + MSG_TABLE[b])) { MSG_POS = MSG_TABLE[b] + rd16(t + 2 + 2 * i); return; }
    hook_note("no such message", id, 0);
    MSG_ERROR = 1;
}

/* the E8 rel32 at va -> target */
static void call(u32 va, u32 check, const void *target)
{
    u8 b[5] = { 0xe8 };
    put32(b + 1, (u32)target - (va + 5));
    patch(va, 5, check, b);
}

/* chronicle lines: date TAB event (both strings patched below), the event always starts at the same x */
typedef void (__attribute__((thiscall)) *draw_fn)(void *, int, int, const char *);
static void __attribute__((thiscall)) draw_event(void *self, int x, int y, char *s)
{
    char *t = s;
    while (*t && *t != '\t') t++;
    if (*t) {
        *t = 0;
        ((draw_fn)0x48c3e0)(self, x, y, s);
        *t++ = '\t';
        x += 104;
        s = t;
    }
    ((draw_fn)0x48c3e0)(self, x, y, s);
}

/* 0x4a7fa0 prints a message into 0x723bf8 (at most 254 bytes); its last call 0x4a8130(0) writes the end. All texts of the script come
   by here, before they are measured or copied. */
static void __cdecl msg_end(u32 c)
{
    ((void (__cdecl *)(u32))0x4a8130)(c);
    articles((u8 *)0x723bf8, 255);
}

void text_init(void)
{
    call(0x4a80de, 0x04332d3a, msg_end);
    call(0x414b93, 0xa55e40a8, draw_event);
    patch(0x5d959c, 12, 0xab72d0d5, (const u8 *)"%4d %-4s\t\0\0");
    patch(0x5d95a8, 2, 0xb1c5b28d, (const u8 *)"\t");
    jump(0x48ba8a, 6, 0xaa4de95e, glyph_stub);
    jump(0x48c592, 8, 0x26bbbdf1, adv_stub);
    jump(0x4e7630, 5, 0x4cba49d6, wrap);
    jump(0x4e75e0, 6, 0x7eeb666b, columns);
    jump(0x4a7e30, 9, 0xcad4e07c, msg_seek);
    call(0x4ae752, 0x9bc0a516, measure_window);
    call(0x452d15, 0xf7107b5f, measure_callout);
    /* callout 0x452ca0(text, n): a break after every n bytes, in a buffer of 112 bytes on the stack -> never */
    patch(0x452cc5, 2, 0x5d4572a5, (const u8 *)"\xeb\x44");
    /* status bar: panes as wide as this many blanks ("%12s": 1189 Midsummer needs more) */
    patch(0x5de034, 4, 0x922d96b0, (const u8 *)"%17s");
    patch(0x5de02c, 4, 0xca1a3d9d, (const u8 *)"%61s");
    /* chronicle event 0x413480(this, kind, text, country): strcpy into a 90-byte record (text at 5, u16 at 0x58) -> at most 82
       bytes. mov esi,[esp+14h]; lea edi,[edx+5]; mov ecx,82; l: lodsb; stosb; test al,al; je e; dec ecx; jne l; mov byte[edi],0;
       e: mov eax,edx; pop edi; pop esi */
    patch(0x4134b5, 40, 0x2f12d483, (const u8 *)"\x8b\x74\x24\x14\x8d\x7a\x05\xb9\x52\x00\x00\x00\xac\xaa\x84\xc0\x74\x06\x49\x75"
          "\xf7\xc6\x07\x00\x8b\xc2\x5f\x5e\x90\x90\x90\x90\x90\x90\x90\x90\x90\x90\x90\x90");
    call(0x452434, 0xbaa5509a, lines_215);
    call(0x424864, 0x83884243, lines_761);
    call(0x4521c8, 0xcde16769, fixed_columns);
}
