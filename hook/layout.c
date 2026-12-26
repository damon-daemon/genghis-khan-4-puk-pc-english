/* Lists and tabs for English: a list column is as wide as its header and texts need (the game's widths fit two kanji), tabs have no
   least width. */
typedef unsigned char u8;
typedef unsigned int u32;
typedef void *HANDLE;
#define WINAPI __stdcall

#ifdef NAMETEST
void names_test(void);                       /* names.c */
#endif

typedef int (WINAPI *send_fn)(HANDLE, u32, u32, u32);
static send_fn send;
void layout_init(void *real_SendMessageA) { send = (send_fn)real_SendMessageA; }

struct column { u32 mask; int fmt, cx; char *text; int max, sub; };
struct item { u32 mask; int item, sub; u32 state, smask; char *text; };

static int need(HANDLE wnd, const char *s, int pad) { return send(wnd, 0x1011 /* LVM_GETSTRINGWIDTHA */, 0, (u32)s) + pad; }

/* Texts given by callback cannot be measured: the longest one for some headers. */
static const char *longest(const char *head)
{
    static const char *const T[][2] = { { "Rank", "Son-in-law" } };
    for (u32 i = 0; i < sizeof T / sizeof *T; i++) {
        const char *a = T[i][0], *b = head;
        while (*a && *a == *b) a++, b++;
        if (!*a && !*b) return T[i][1];
    }
    return 0;
}

#ifdef CHRONTEST
void chron_test(void);
#endif
int WINAPI h_SendMessageA(HANDLE wnd, u32 msg, u32 wp, u32 lp)
{
    if (msg == 0x101b && lp) {                               /* LVM_INSERTCOLUMNA */
#ifdef NAMETEST
        names_test();
#endif
#ifdef CHRONTEST
        chron_test();
#endif
        struct column c = *(struct column *)lp;
        if ((c.mask & 6) == 6 && c.text && (u32)c.text != ~0u) {
            const char *l = longest(c.text);
            int n = need(wnd, c.text, 18), m = l ? need(wnd, l, 14) : 0;
            if (m > n) n = m;
            if (n > c.cx) c.cx = n;
            return send(wnd, msg, wp, (u32)&c);
        }
    }
    if ((msg == 0x1006 || msg == 0x1007 || msg == 0x102e) && lp) {   /* LVM_SETITEMA, LVM_INSERTITEMA, LVM_SETITEMTEXTA */
        const struct item *it = (const struct item *)lp;
        int r = send(wnd, msg, wp, lp);
        if ((msg == 0x102e || it->mask & 1) && it->text && (u32)it->text != ~0u) {
            int n = need(wnd, it->text, it->sub ? 14 : 34);  /* first column: room for the icon */
            if (n > send(wnd, 0x101d, it->sub, 0)) send(wnd, 0x101e, it->sub, n & 0xffff);
        }
        return r;
    }
    if (msg == 0x1307 && !wp) send(wnd, 0x1331 /* TCM_SETMINTABWIDTH */, 0, 1);
    return send(wnd, msg, wp, lp);
}
