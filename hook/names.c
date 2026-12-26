/* Name generator (new generals, consorts, countries, towns) for Latin letters.

   The game joins name pieces with strcat, no separator and no length check, and copies the result into fields of 17 (generals,
   consorts), 19 (countries) and 21 bytes (towns). The English pieces are in tl/exestr.txt (surnames end in a space, VA@REF for a
   character read differently in China, Korea and Japan). Here:
     - every generated name passes a "is it taken?" call before it is stored: tidy() first (case, spaces, length)
     - 0x4bc0d0 (this, out, count, flag) appends random katakana: random romaji syllables instead
     - a child's surname (Japan, China, Korea) was cut from the father's name by kanji: the father's first word instead */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef int BOOL;
#define WINAPI __stdcall
__declspec(dllimport) BOOL WINAPI VirtualProtect(void *, u32, u32, u32 *);
void hook_note(const char *s, u32 a, u32 b);

int names_ok, names_bad;

#define RND(n) (((u16 (__cdecl *)(int))0x496eb0)(n))         /* 0 .. n - 1 */
static int low(u8 c) { return c >= 'a' && c <= 'z'; }
static int up(u8 c) { return c >= 'A' && c <= 'Z'; }
static int len(const u8 *s) { int n = 0; while (s[n]) n++; return n; }
static int starts(const u8 *s, const char *w) { while (*w) if (*s++ != (u8)*w++) return 0; return 1; }

/* "Yamada YoriIe" -> "Yamada Yoriie", "Fujiwara Yoshitsuna" -> "F. Yoshitsuna" */
void __cdecl tidy(u8 *s, int max)
{
    int n = 0, i, sp = 0;
    for (i = 0; s[i] == ' '; i++) ;
    for (; s[i]; i++) if (s[i] != ' ' || (s[i + 1] && s[i + 1] != ' ')) s[n++] = s[i];
    s[n] = 0;
    for (i = 0; i < n; i++) {
        if (i && (low(s[i - 1]) || up(s[i - 1])) && up(s[i])) s[i] += 32;
        else if ((!i || s[i - 1] == ' ') && low(s[i]) && !starts(s + i, "al-") && !starts(s + i, "de ")) s[i] -= 32;
    }
    for (i = 1; i < n && !sp; i++) if (s[i] == ' ') sp = i;
    if (n > max && sp)                                       /* Jeong Hyeon-seong -> Jeong Hyeonseong */
        for (i = sp; i < n; i++) if (s[i] == '-') { for (; i < n; i++) s[i] = s[i + 1]; n--; }
    if (n > max && sp > 1) {
        s[1] = '.';
        for (i = 2; (s[i] = s[i + sp - 2]); i++) ;
        n = i;
    }
    if (n > max) s[max] = 0;
}

typedef void *(__cdecl *taken_fn)(u8 *);
static void *__cdecl taken_general(u8 *s) { tidy(s, 16); return ((taken_fn)0x4be4f0)(s); }
static void *__cdecl taken_consort(u8 *s) { tidy(s, 16); return ((taken_fn)0x4c03f0)(s); }   /* 0x4c0370 is asked next */
static void *__cdecl taken_country(u8 *s) { tidy(s, 18); return ((taken_fn)0x4c0f00)(s); }
static void *__cdecl taken_town(u8 *s) { tidy(s, 20); return ((taken_fn)0x4c1540)(s); }

static void __thiscall syllables(void *this, u8 *out, int count, int flag)
{
    static const char ON[16][3] = { "", "l", "k", "s", "t", "n", "h", "m", "r", "g", "d", "b", "sh", "ch", "j", "z" };
    int n = len(out), first = n, end = n + 2 * count + 1;
    (void)this; (void)flag;
    if (end > 16) end = 16;
    while (count-- > 0) {
        const char *c = ON[RND(16)];
        if (n + len((const u8 *)c) + 1 > end) continue;
        while (*c) out[n++] = (u8)*c++;
        out[n++] = (u8)"aeiou"[RND(5)];
        out[n] = 0;
    }
    if (n > first && (!first || out[first - 1] == ' ')) out[first] -= 32;
}

struct maker { u16 tries, pad; u8 *person; };
static struct maker *cur;
static void __thiscall make_general(struct maker *m) { cur = m; ((void (__thiscall *)(struct maker *))0x4bf680)(m); }

/* in place of the pick from a table of surnames: "Hojo " of the father Hojo Tokimune */
static const u8 *__thiscall surname(void *table)
{
    static u8 buf[20];
    if (cur && cur->tries < 10) {
        const u8 *f = ((const u8 *(__thiscall *)(void *))0x45d990)(cur->person);
        if (f && f[4] < 0x80)
            for (int i = 0; i < 16 && f[4 + i]; i++) {
                buf[i] = f[4 + i];
                if (buf[i] == ' ' && i && !starts(f + 5 + i, "Khan")) { buf[i + 1] = 0; return buf; }
            }
    }
    return ((const u8 *(__thiscall *)(void *))0x4bc0b0)(table);
}

/* scenario titles: 16 letters fit the field in SCEDATn.CK; the dialogs have 26 bytes for title + " 1189" */
static int __thiscall read_title(void *file, void *h, u8 *d, int n)
{
    static const char *const T[] = { "Wolf of the Steppe", "Howl of the Wolves", "Wolf from the West" };
    int r = ((int (__thiscall *)(void *, void *, u8 *, int))0x56cc80)(file, h, d, n);
    for (u32 i = 0; i < sizeof T / sizeof *T; i++) {
        int k = 0;
        while (k < 16 && d[k] == (u8)T[i][k]) k++;
        if (k == 16 && !d[16]) for (; (d[k] = (u8)T[i][k]); k++) ;
    }
    return r;
}

/* E8 / E9 at va that goes to old -> to */
static void redirect(u32 va, u8 op, u32 old, const void *to)
{
    u8 *p = (u8 *)va;
    u32 v = (u32)to - (va + 5), prot;
    if (p[0] != op || *(u32 *)(p + 1) != old - (va + 5)) { names_bad++; hook_note("names patch bad at", va, 0); return; }
    VirtualProtect(p, 5, 0x40, &prot);
    *(u32 *)(p + 1) = v;
    VirtualProtect(p, 5, prot, &prot);
    names_ok++;
}

void names_init(void)
{
    static const u32 BASE[] = { 0x4bea41, 0x4beaa1, 0x4beb01, 0x4beb61, 0x4bec31, 0x4bec91, 0x4bef20, 0x4bef78, 0x4befb1, 0x4bf8ac,
                                0x4c05bf, 0x4c061f, 0x4c067f, 0x4c0715, 0x4c07b5, 0x4c0900, 0x4c133c, 0x4c16f0, 0x4c1764 };
    static const u32 SUR[] = { 0x4be6b0, 0x4be781, 0x4be7f0, 0x4bf305 };
    for (u32 i = 0; i < sizeof BASE / 4; i++) redirect(BASE[i], 0xe8, 0x4bc0d0, (void *)syllables);
    for (u32 i = 0; i < sizeof SUR / 4; i++) redirect(SUR[i], 0xe8, 0x4bc0b0, (void *)surname);
    redirect(0x4deda6, 0xe8, 0x56cc80, (void *)read_title);
    redirect(0x4e1636, 0xe8, 0x56cc80, (void *)read_title);
    redirect(0x4be4df, 0xe8, 0x4bf680, (void *)make_general);
    redirect(0x4bf8b6, 0xe8, 0x4be4f0, (void *)taken_general);
    redirect(0x4c0938, 0xe8, 0x4c03f0, (void *)taken_consort);
    redirect(0x4c1374, 0xe8, 0x4c0f00, (void *)taken_country);
    redirect(0x4c13a3, 0xe8, 0x4c0f00, (void *)taken_country);
    redirect(0x4c1733, 0xe8, 0x4c1540, (void *)taken_town);
}

#ifdef NAMETEST                              /* HOOK_CFLAGS=-DNAMETEST: samples into TEXTLOG.TXT when the first list opens (layout.c) */
void hook_str(const char *pre, const char *s);
#define DATA ((void *)0x5ebcb0)
static u8 *general(int id) { return ((u8 *(__thiscall *)(void *, int))0x412390)(DATA, id); }
static u8 *town(int id) { return ((u8 *(__thiscall *)(void *, int))0x403ca0)(DATA, id); }
static void copy(u8 *d, const u8 *s, int n) { while (n--) *d++ = *s++; }
void names_test(void)
{
    static int done;
    static u8 rec[0x200], keep[200];
    u32 obj[16];
    if (!general(0)[4] || !town(0)[1] || done++) return;
    for (int c = 0; c <= 0x38; c++)
        for (int k = 0; k < 12; k++) {
            copy(rec, general(0), 60); rec[0x15] = (u8)c; rec[0x20] = rec[0x21] = 0xff;
            ((void *(__thiscall *)(void *, void *))0x4be4d0)(obj, rec);
            hook_note("G culture", c, 0); hook_str("G", (char *)rec + 4);
        }
    for (int f = 0; f < 0xcc; f++)
        for (int k = 0; k < 2; k++) {
            copy(rec, general(f), 60); rec[0x20] = (u8)f; rec[0x21] = 0;
            ((void *(__thiscall *)(void *, void *))0x4be4d0)(obj, rec);
            hook_str("F", (char *)general(f) + 4); hook_str("S", (char *)rec + 4);
        }
    for (int c = 0; c <= 0x38; c++)
        for (int k = 0; k < 8; k++) {
            for (int i = 0; i < 64; i++) rec[i] = 0;
            rec[0x13] = (u8)c;
            ((void *(__thiscall *)(void *, void *))0x4c0310)(obj, rec);
            hook_note("C culture", c, 0); hook_str("C", (char *)rec + 2);
        }
    for (int t = 0; t < 42; t++)
        for (int k = 0; k < 3; k++) {
            u8 *p = town(t);
            for (int i = 0; i < 0x130; i++) rec[i] = 0;
            ((void *(__thiscall *)(void *, void *, void *, void *))0x4c0e90)(obj, rec, p, general(k * 70));
            hook_str("N", (char *)rec + 1);
            copy(keep, p, 200);
            ((void *(__thiscall *)(void *, void *))0x4c1480)(obj, p);
            hook_str("from", (char *)keep + 1); hook_str("T", (char *)p + 1);
            copy(p, keep, 200);
        }
}
#endif
#ifdef CHRONTEST                             /* HOOK_CFLAGS=-DCHRONTEST: sample events and reign records when the first list opens (layout.c) */
void chron_test(void)
{
    static int done;
    static const char *const T[] = {
        "In the streets of Constantinople, Kumagai Naozane learns of the Arabian Nights",
        "Jingnan Campaign: Zhu Di ousts the Jianwen Emperor, becomes the Yongle Emperor",
        "  Stalwart Kumagai Naozane and 10 others join the enemy",
        "WWWW 82 letters at most, then cut: 45678901234567890123456789012345678901234567890|XXXXXXXXXXXX",
        "Marriage ties formed with Southern Song" };
    u8 *data = (u8 *)0x5ebcb0, *who = 0;
    for (int i = 0; i < 400; i++) {          /* Genghis Khan */
        u8 *g = ((u8 *(__thiscall *)(void *, int))0x412390)(data, i);
        if (g[4] == 'G' && g[5] == 'e' && g[6] == 'n') { who = g; break; }
    }
    if (!who || done++) return;
    for (int i = 0; i < 5; i++)
        ((void *(__thiscall *)(void *, int, const char *, void *))0x413480)((void *)0x68b278, 15, T[i], 0);
    for (int i = 0; i < 5; i++) {

        ((void *(__thiscall *)(void *, void *, int))0x4134f0)((void *)0x68b278, who, i);
    }
}
#endif
