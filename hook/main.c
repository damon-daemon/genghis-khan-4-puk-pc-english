/* Our KOEIDSND.DLL for Genghis Khan IV (Aoki Ookami to Shiroki Mejika IV) with Power-Up Kit (Koei 1998, Windows 95): runtime
   patches of CKW95.EXE.

   The game's sound effects are in KOEIDSND.DLL. Ours takes that name, the player's original is renamed to KOEIDSNJ.DLL and all
   exports are forwarded to it (exports.def). No file of the game is changed. The loader runs our DllMain before the EXE's first
   instruction: patches (exepatch.c, text.c) and the data file redirect (datafiles.c). */
typedef unsigned char u8;
typedef unsigned int u32;
typedef int BOOL;
typedef void *HANDLE;
#define WINAPI __stdcall
__declspec(dllimport) HANDLE WINAPI GetModuleHandleA(const char *);
__declspec(dllimport) BOOL WINAPI VirtualProtect(void *, u32, u32, u32 *);

void log_init(HANDLE self);                  /* log.c: TEXTLOG.TXT, only if it exists */
void hook_note(const char *s, u32 a, u32 b);
void exe_patches(u8 *base);                  /* exepatch.c */
extern int patch_ok, patch_bad;
void text_init(void);                        /* text.c */
extern int text_ok, text_bad;
void names_init(void);                       /* names.c */
extern int names_ok, names_bad;
void data_init(HANDLE self, void *real_CreateFileA);   /* datafiles.c */
void help_init(void *real_WinHelpA);
HANDLE WINAPI h_CreateFileA(const char *, u32, u32, void *, u32, u32, HANDLE);
BOOL WINAPI h_WinHelpA(HANDLE, const char *, u32, u32);
void rsrc_init(void *real_LockResource, void *real_LoadMenuA, void *real_LoadStringA);   /* rsrc.c */
void *WINAPI h_LockResource(HANDLE);
HANDLE WINAPI h_LoadMenuA(HANDLE, const char *);
int WINAPI h_LoadStringA(HANDLE, u32, char *, int);
void layout_init(void *real_SendMessageA);   /* layout.c */
int WINAPI h_SendMessageA(HANDLE, u32, u32, u32);

#define GAME_STAMP 912654455u                /* CKW95.EXE of the Power-Up Kit: PE timestamp */

static int streqi(const char *a, const char *b)
{
    for (;; a++, b++) {
        if ((*a | 0x20) != (*b | 0x20)) return 0;
        if (!*a) return 1;
    }
}

static void **import_slot(u8 *base, const char *dll, const char *fn)
{
    u32 pe = *(u32 *)(base + 0x3c), irva = *(u32 *)(base + pe + 0x80);
    for (u32 *d = (u32 *)(base + irva); d[3]; d += 5) {
        if (!streqi((const char *)(base + d[3]), dll) || !d[0]) continue;
        u32 *names = (u32 *)(base + d[0]);
        for (int i = 0; names[i]; i++)
            if (!(names[i] & 0x80000000) && streqi((const char *)(base + names[i] + 2), fn))
                return (void **)(base + d[4]) + i;
    }
    return 0;
}

static void set_slot(void **slot, void *fn)
{
    u32 old;
    VirtualProtect(slot, 4, 0x04, &old);
    *slot = fn;
    VirtualProtect(slot, 4, old, &old);
}

BOOL WINAPI DllMain(HANDLE inst, u32 reason, void *res)
{
    (void)res;
    if (reason == 1) {
        void **cf, **wh, **lr, **lm, **ls, **sm;
        u8 *exe = GetModuleHandleA(0);       /* not the PEB: Windows 95 / 98 have none */
        log_init(inst);
        if (exe != (u8 *)0x400000 || *(u32 *)(exe + *(u32 *)(exe + 0x3c) + 8) != GAME_STAMP) {
            hook_note("not the known CKW95.EXE", (u32)exe, 0);
            return 1;
        }
        exe_patches(exe);
        hook_note("exe patches ok/bad", patch_ok, patch_bad);
        text_init();
        hook_note("text patches ok/bad", text_ok, text_bad);
        names_init();
        hook_note("name patches ok/bad", names_ok, names_bad);
        if ((cf = import_slot(exe, "KERNEL32.dll", "CreateFileA"))) {
            data_init(inst, *cf);
            set_slot(cf, (void *)h_CreateFileA);
        } else hook_note("CreateFileA import missing", 0, 0);
        if ((wh = import_slot(exe, "USER32.dll", "WinHelpA"))) {
            help_init(*wh);
            set_slot(wh, (void *)h_WinHelpA);
        }
        if ((sm = import_slot(exe, "USER32.dll", "SendMessageA"))) {
            layout_init(*sm);
            set_slot(sm, (void *)h_SendMessageA);
        }
        lr = import_slot(exe, "KERNEL32.dll", "LockResource");
        lm = import_slot(exe, "USER32.dll", "LoadMenuA");
        ls = import_slot(exe, "USER32.dll", "LoadStringA");
        if (lr && lm && ls) {
            rsrc_init(*lr, *lm, *ls);
            set_slot(lr, (void *)h_LockResource);
            set_slot(lm, (void *)h_LoadMenuA);
            set_slot(ls, (void *)h_LoadStringA);
        } else hook_note("resource imports missing", (u32)lr, (u32)lm);
    }
    return 1;
}
