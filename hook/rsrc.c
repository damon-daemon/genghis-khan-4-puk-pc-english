/* English menus, dialogs and string tables (build/rsrc.h, made by tools/rsrc.py from the EXE's own templates).

   MFC (linked into the EXE) loads a dialog with FindResource / LoadResource / LockResource and gives the template to
   CreateDialogIndirectParamA, sometimes as a copy with another font: so LockResource is the place to swap it. The real LockResource
   gives the address of the data in the EXE's image; that address identifies the dialog. Menus and strings are asked for by number.
   Everything unknown goes to the real function. */
typedef unsigned char u8;
typedef unsigned int u32;
typedef void *HANDLE;
#define WINAPI __stdcall
__declspec(dllimport) HANDLE WINAPI LoadMenuIndirectA(const void *);
#include "rsrc.h"
#define COUNT(a) (sizeof (a) / sizeof *(a))

static void *(WINAPI *real_lock)(HANDLE);
static HANDLE (WINAPI *real_menu)(HANDLE, const char *);
static int (WINAPI *real_string)(HANDLE, u32, char *, int);

void rsrc_init(void *lock, void *menu, void *string)
{
    *(void **)&real_lock = lock;
    *(void **)&real_menu = menu;
    *(void **)&real_string = string;
}

void *WINAPI h_LockResource(HANDLE res)
{
    void *p = real_lock(res);
    for (u32 i = 0; i < COUNT(DIALOGS); i++)
        if ((u32)p == DIALOGS[i].va) return (void *)DIALOGS[i].t;
    return p;
}

HANDLE WINAPI h_LoadMenuA(HANDLE inst, const char *name)
{
    for (u32 i = 0; i < COUNT(MENUS); i++)
        if ((u32)name == MENUS[i].id) return LoadMenuIndirectA(MENUS[i].t);
    return real_menu(inst, name);
}

int WINAPI h_LoadStringA(HANDLE inst, u32 id, char *buf, int size)
{
    if (size > 0)
        for (u32 i = 0; i < COUNT(STRINGS); i++)
            if (id == STRINGS[i].id) {
                int n = 0;
                for (const char *s = STRINGS[i].s; *s && n < size - 1; ) buf[n++] = *s++;
                buf[n] = 0;
                return n;
            }
    return real_string(inst, id, buf, size);
}
