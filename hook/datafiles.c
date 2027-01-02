/* Changed data files (MESSAGE.CK, graphics ...) for CKW95.EXE, without touching the originals.

   CK4EN.PAK (next to our DLL; tools/ck4pak.py) holds one diff per changed file against Koei's
   original. data_init() (main.c):
   for each entry, if english\<name> already holds the expected result (size + CRC-32) it is used;
   else the original in the game folder is checked (size + CRC-32: the release we diffed
   against), the diff applied and the result written to english\<name>. Files that don't check out
   are skipped (logged), the game then reads the Japanese original.
   The scenario files and NEWNAME.CK are stored as a list of name fields instead (prepare_fields): they may be changed ones (unit
   fixes made by players), and the copy is made from the file in the game folder at every start.
   h_CreateFileA (EXE import; also used by MFC CFile, which passes full paths) opens english\<name> instead of <name>
   (any folder, any case) when it is opened without write access and the entry is ready. */
typedef unsigned char u8;
typedef unsigned int u32;
typedef int BOOL;
typedef void *HANDLE;
#define WINAPI __stdcall
#define BAD ((HANDLE)-1)

__declspec(dllimport) HANDLE WINAPI CreateFileA(const char *, u32, u32, void *, u32, u32, HANDLE);
__declspec(dllimport) BOOL WINAPI ReadFile(HANDLE, void *, u32, u32 *, void *);
__declspec(dllimport) BOOL WINAPI WriteFile(HANDLE, const void *, u32, u32 *, void *);
__declspec(dllimport) u32 WINAPI GetFileSize(HANDLE, u32 *);
__declspec(dllimport) BOOL WINAPI CloseHandle(HANDLE);
__declspec(dllimport) BOOL WINAPI CreateDirectoryA(const char *, void *);
__declspec(dllimport) BOOL WINAPI MoveFileA(const char *, const char *);
__declspec(dllimport) BOOL WINAPI DeleteFileA(const char *);
__declspec(dllimport) void *WINAPI VirtualAlloc(void *, u32, u32, u32);
__declspec(dllimport) BOOL WINAPI VirtualFree(void *, u32, u32);
__declspec(dllimport) u32 WINAPI GetModuleFileNameA(HANDLE, char *, u32);
void hook_note(const char *s, u32 a, u32 b);
void hook_str(const char *pre, const char *s);

#define MAXF 64
#define ENTRY 44                /* bytes of a pack entry */
#define DIRNAME "english\\"
static struct { char name[16]; int ready, used; } files[MAXF];
static int nfiles;
static char dir[300];          /* game folder with trailing slash */
static int dirlen;
static HANDLE (WINAPI *o_CreateFileA)(const char *, u32, u32, void *, u32, u32, HANDLE);

static u32 crctab[256];
static u32 crc32(const u8 *p, u32 n)
{
    u32 c = 0xffffffffu;
    if (!crctab[1])
        for (u32 i = 0; i < 256; i++) {
            u32 v = i;
            for (int k = 0; k < 8; k++) v = v & 1 ? 0xedb88320u ^ (v >> 1) : v >> 1;
            crctab[i] = v;
        }
    while (n--) c = crctab[(c ^ *p++) & 0xff] ^ (c >> 8);
    return ~c;
}

static int lower(int c) { return c >= 'A' && c <= 'Z' ? c + 32 : c; }
static int eqi(const char *a, const char *b)
{
    for (; lower((u8)*a) == lower((u8)*b); a++, b++)
        if (!*a) return 1;
    return 0;
}
static u32 rd32(const u8 *p) { return p[0] | p[1] << 8 | p[2] << 16 | (u32)p[3] << 24; }

static char *path(char *out, const char *sub, const char *name, const char *ext)
{
    char *o = out;
    for (int i = 0; i < dirlen; i++) *o++ = dir[i];
    while (*sub) *o++ = *sub++;
    while (*name) *o++ = *name++;
    while (*ext) *o++ = *ext++;
    *o = 0;
    return out;
}

/* whole file into new memory (VirtualFree it), room = least size of the memory; 0 if missing */
static u8 *load_room(const char *p, u32 *size, u32 room)
{
    HANDLE h = o_CreateFileA(p, 0x80000000u, 1, 0, 3, 0x80, 0);
    u8 *m;
    u32 got;
    if (h == BAD) return 0;
    *size = GetFileSize(h, 0);
    m = VirtualAlloc(0, (*size > room ? *size : room) + 1, 0x3000, 0x04);
    if (m && (!ReadFile(h, m, *size, &got, 0) || got != *size)) { VirtualFree(m, 0, 0x8000); m = 0; }
    CloseHandle(h);
    return m;
}

static u8 *load(const char *p, u32 *size) { return load_room(p, size, 0); }

static u32 uleb(const u8 **p, const u8 *end)
{
    u32 v = 0;
    for (int s = 0; *p < end && s < 35; s += 7) {
        u8 b = *(*p)++;
        v |= (u32)(b & 0x7f) << s;
        if (!(b & 0x80)) return v;
    }
    return 0xffffffffu;
}

/* WinHelp's packing of pictures; 0 unless it gives exactly n bytes */
static int unlz(const u8 *p, const u8 *end, u8 *out, u32 max, u32 *n)
{
    u32 o = 0;
    while (p < end) {
        u8 f = *p++;
        for (int b = 0; b < 8 && p < end; b++, f >>= 1) {
            u32 k, l, d;
            if (!(f & 1)) { if (o >= max) return 0; out[o++] = *p++; continue; }
            if (p + 1 >= end) { p = end; break; }
            k = p[0] | p[1] << 8; p += 2; d = (k & 0xfff) + 1; l = (k >> 12) + 3;
            if (d > o || l > max - o) return 0;
            while (l--) { out[o] = out[o - d]; o++; }
        }
    }
    *n = o;
    return 1;
}

static int unrle(const u8 *p, const u8 *end, u8 *out, u32 n)
{
    u32 o = 0;
    while (p < end) {
        u8 c = *p++;
        u32 l = c & 0x7f;
        if (l > n - o || (c & 0x80 ? l > (u32)(end - p) : p >= end)) return 0;
        if (c & 0x80) while (l--) out[o++] = *p++;
        else { while (l--) out[o++] = *p; p++; }
    }
    return o == n;
}

static int unpack(const u8 *p, u32 len, u32 kind, u8 *out, u32 n)
{
    u32 k, max = 2 * n + 64;
    u8 *m;
    int ok;
    if (kind == 2) return unlz(p, p + len, out, n, &k) && k == n;
    if (kind == 1) return unrle(p, p + len, out, n);
    if (kind != 3 || !(m = VirtualAlloc(0, max, 0x3000, 0x04))) return 0;
    ok = unlz(p, p + len, m, max, &k) && unrle(m, m + k, out, n);
    VirtualFree(m, 0, 0x8000);
    return ok;
}

/* apply ops to old -> out (new_size bytes); 1 if well-formed. old has room for total bytes: the unpacked pictures go behind it */
static int apply(u8 *old, u32 osz, u32 total, const u8 *p, const u8 *end, u8 *out, u32 nsz)
{
    u32 o = 0, last = 0;
    while (p < end) {
        u8 t = *p++;
        u32 n, z, src;
        if (t == 2) return o == nsz;
        n = uleb(&p, end);
        if (t == 3) {
            u32 len = uleb(&p, end), kind = uleb(&p, end), size = uleb(&p, end);
            if (n > osz || len > osz - n || size > total - osz || size > 0x1000000 || !unpack(old + n, len, kind, old + osz, size)) return 0;
            osz += size;
            continue;
        }
        if (n > nsz - o) return 0;
        if (t == 0) {
            if (n > (u32)(end - p)) return 0;
            for (u32 i = 0; i < n; i++) out[o++] = *p++;
        } else if (t == 1) {
            z = uleb(&p, end);
            src = z & 1 ? last - (z >> 1) - 1 : last + (z >> 1);
            if (src > osz || n > osz - src) return 0;
            for (u32 i = 0; i < n; i++) out[o++] = old[src + i];
            last = src + n;
        } else return 0;
    }
    return 0;
}

static int write_file(const char *p, const u8 *m, u32 n)
{
    char tmp[340];
    u32 w;
    int i = 0;
    HANDLE h;
    for (; p[i]; i++) tmp[i] = p[i];
    for (const char *e = ".tmp"; *e; ) tmp[i++] = *e++;
    tmp[i] = 0;
    h = o_CreateFileA(tmp, 0x40000000u, 0, 0, 2 /* CREATE_ALWAYS */, 0x80, 0);
    if (h == BAD) return 0;
    BOOL ok = WriteFile(h, m, n, &w, 0) && w == n;
    CloseHandle(h);
    if (ok) {
        DeleteFileA(p);                    /* MoveFileExA does not work on Windows 95 / 98 */
        if (MoveFileA(tmp, p)) return 1;
    }
    DeleteFileA(tmp);
    return 0;
}

struct field { u32 at, cap, kind, pad, crc, len; const u8 *en; };

/* next field of the list, f->at + f->cap = end of the last one; 0 at the end or if malformed */
static int next_field(const u8 **p, const u8 *end, struct field *f)
{
    u32 skip, last = f->at + f->cap;
    if (*p >= end) return 0;
    skip = uleb(p, end); f->cap = uleb(p, end);
    if (skip > 0x1000000 || f->cap > 0x1000 || end - *p < 6) return 0;
    f->at = last + skip; f->kind = (*p)[0]; f->pad = (*p)[1]; f->crc = rd32(*p + 2); *p += 6;
    f->len = uleb(p, end);
    if (f->len >= f->cap || f->len > (u32)(end - *p)) return 0;
    f->en = *p; *p += f->len;
    return 1;
}

/* our names into m (sz bytes), in place; a field with a text we don't know stays. -> fields left alone */
static u32 put_fields(u8 *m, u32 sz, const u8 *list, const u8 *end)
{
    struct field f = { 0 };
    u32 left = 0;
    for (const u8 *p = list; next_field(&p, end, &f) && f.at + f.cap <= sz; ) {
        struct field g = f;
        u8 *d = m + f.at;
        u32 n = 0, c;
        while (n < f.cap && d[n]) n++;
        c = crc32(d, n);
        if (c != f.crc) {                                    /* a name from another place of the same kind? */
            const u8 *q = list;
            int found = 0;
            g.at = g.cap = 0;
            while (!found && next_field(&q, end, &g)) found = g.kind == f.kind && g.crc == c && g.len < f.cap;
            if (!found) { left++; continue; }
        }
        for (n = 0; n < f.cap; n++) d[n] = n < g.len ? g.en[n] : n == g.len ? 0 : (u8)f.pad;
    }
    return left;
}

/* an entry stored as fields: any file of the right size will do. 1 ready, 0 skipped */
static int prepare_fields(const char *name, u32 osz, const u8 *list, const u8 *end)
{
    char cp[340], op[340];
    u32 sz, csz, left, i = 0;
    u8 *m, *cur;
    int ok = 0;
    if (!(m = load(path(op, "", name, ""), &sz))) { hook_note("data: original missing", 0, 0); return 0; }
    if (sz != osz) hook_note("data: original has another size", sz, osz);
    else {
        if ((left = put_fields(m, sz, list, end))) hook_note("data: changed names left alone", left, 0);
        if ((cur = load(path(cp, DIRNAME, name, ""), &csz))) {
            if (csz == sz) { while (i < sz && cur[i] == m[i]) i++; ok = i == sz; }
            VirtualFree(cur, 0, 0x8000);
        }
        if (!ok && !(ok = write_file(cp, m, sz))) hook_note("data: can't write english folder file", sz, 0);
    }
    VirtualFree(m, 0, 0x8000);
    return ok;
}

/* one entry: 1 ready, 0 skipped */
static int prepare(const u8 *e, const u8 *pak, u32 paksz)
{
    char name[16], cp[340], op[340];
    u32 osz = rd32(e + 16), ocrc = rd32(e + 20), nsz = rd32(e + 24), ncrc = rd32(e + 28);
    u32 off = rd32(e + 32), len = rd32(e + 36), sz, total;
    const u8 *p;
    u8 *old, *cur, *out;
    int ok = 0;
    for (int i = 0; i < 15; i++) name[i] = (char)e[i];
    name[15] = 0;
    if (off > paksz || len > paksz - off) { hook_note("data: bad pack entry", off, len); return 0; }
    if (rd32(e + 40)) return prepare_fields(name, osz, pak + off, pak + off + len);
    path(cp, DIRNAME, name, "");
    if ((cur = load(cp, &sz))) {                         /* already built */
        ok = sz == nsz && crc32(cur, sz) == ncrc;
        VirtualFree(cur, 0, 0x8000);
        if (ok) return 1;
    }
    p = pak + off; total = uleb(&p, p + len);
    if (total < osz || total > 0x8000000) { hook_note("data: bad pack entry", total, osz); return 0; }
    if (!(old = load_room(path(op, "", name, ""), &sz, total))) { hook_note("data: original missing", 0, 0); return 0; }
    if (sz != osz || crc32(old, sz) != ocrc) {
        hook_note("data: original differs (size, crc)", sz, crc32(old, sz));
        VirtualFree(old, 0, 0x8000);
        return 0;
    }
    if ((out = VirtualAlloc(0, nsz + 1, 0x3000, 0x04))) {
        if (!apply(old, osz, total, p, pak + off + len, out, nsz) || crc32(out, nsz) != ncrc)
            hook_note("data: diff failed", nsz, 0);
        else if (!write_file(cp, out, nsz))
            hook_note("data: can't write english folder file", nsz, 0);
        else ok = 1;
        VirtualFree(out, 0, 0x8000);
    }
    VirtualFree(old, 0, 0x8000);
    return ok;
}

void data_init(HANDLE self, void *real_CreateFileA)
{
    char pp[340];
    u8 *pak;
    u32 paksz, n;
    o_CreateFileA = real_CreateFileA;
    GetModuleFileNameA(self, dir, 260);
    for (int i = 0; dir[i]; i++) if (dir[i] == '\\' || dir[i] == '/') dirlen = i + 1;
    dir[dirlen] = 0;
    if (!(pak = load(path(pp, "", "CK4EN.PAK", ""), &paksz))) { hook_note("data: no CK4EN.PAK", 0, 0); return; }
    if (paksz < 12 || rd32(pak) != 0x50344b43u /* "CK4P" */ || rd32(pak + 4) != 3
        || (n = rd32(pak + 8)) > MAXF || 12 + ENTRY * n > paksz) {
        hook_note("data: bad CK4EN.PAK", paksz, 0);
        VirtualFree(pak, 0, 0x8000);
        return;
    }
    path(pp, DIRNAME, "", "");
    CreateDirectoryA(pp, 0);
    for (u32 k = 0; k < n; k++) {
        const u8 *e = pak + 12 + ENTRY * k;
        for (int i = 0; i < 15; i++) files[nfiles].name[i] = (char)e[i];
        files[nfiles].ready = prepare(e, pak, paksz);
        hook_note(files[nfiles].name, files[nfiles].ready, rd32(e + 24));
        nfiles++;
    }
    VirtualFree(pak, 0, 0x8000);
}

static int nlogged;

/* the english\\ copy of a file the game opens, or 0 */
static const char *redirect(const char *p, int write, char *np)
{
    const char *b = p;
    if (!p) return 0;
    if (nlogged < 200) { nlogged++; hook_str(write ? "open w" : "open r", p); }
    if (write) return 0;
    for (const char *q = p; *q; q++) if (*q == '\\' || *q == '/' || *q == ':') b = q + 1;
    for (int k = 0; k < nfiles; k++)
        if (files[k].ready && eqi(b, files[k].name)) {
            if (!files[k].used++) hook_note("data: opened english copy", k, 0);
            return path(np, DIRNAME, files[k].name, "");
        }
    return 0;
}

HANDLE WINAPI h_CreateFileA(const char *p, u32 acc, u32 share, void *sa, u32 disp, u32 fl, HANDLE t)
{
    char np[340];
    const char *e = redirect(p, (acc & 0x40000000u) != 0, np);
    return o_CreateFileA(e ? e : p, acc, share, sa, disp, fl, t);
}

/* Help > topics: the English help file, if it and its contents file are ready (winhlp32 opens them itself) */
static BOOL (WINAPI *o_WinHelpA)(HANDLE, const char *, u32, u32);
void help_init(void *real_WinHelpA) { o_WinHelpA = real_WinHelpA; }

static int is_ready(const char *name)
{
    for (int k = 0; k < nfiles; k++) if (eqi(files[k].name, name)) return files[k].ready;
    return 0;
}

BOOL WINAPI h_WinHelpA(HANDLE wnd, const char *file, u32 cmd, u32 data)
{
    static char np[340];
    const char *b = file;
    for (const char *s = file; s && *s; s++) if (*s == '\\' || *s == '/' || *s == ':') b = s + 1;
    if (b && eqi(b, "CKW95.HLP") && is_ready("CKW95.HLP") && is_ready("CKW95.CNT")) file = path(np, DIRNAME, "CKW95.HLP", "");
    else if (b && eqi(b, "CKW95T.HLP") && is_ready("CKW95T.HLP")) file = path(np, DIRNAME, "CKW95T.HLP", "");
    hook_note("help (command, data)", cmd, data);
    if (file) hook_str("help", file);
    return o_WinHelpA(wnd, file, cmd, data);
}
