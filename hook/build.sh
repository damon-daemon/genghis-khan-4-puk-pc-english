#!/bin/bash
# Build our KOEIDSND.DLL -> ../build/KOEIDSND.DLL. Inputs in ../build: font.h (tools/fontgen.py), rsrc.h (menus, dialogs), patches.h (EXE strings;
# empty if missing). Needs clang, lld-link, llvm-dlltool. -march=pentium, version 4.0: Windows 95 loads and runs it.
set -e
cd "$(dirname "$0")"; B=../build; mkdir -p $B
[ -f $B/patches.h ] || printf 'static u8 BLOB[1];\n#define NPATCHES 0u\nstatic const struct patch PATCHES[1];\n' > $B/patches.h
printf 'LIBRARY KERNEL32.dll\nEXPORTS\nGetModuleFileNameA@12\nCreateFileA@28\nWriteFile@20\nGetFileAttributesA@4\nVirtualProtect@16\nFlushInstructionCache@12\nGetCurrentProcess@0\nReadFile@20\nGetFileSize@8\nCloseHandle@4\nCreateDirectoryA@8\nMoveFileA@8\nDeleteFileA@4\nVirtualAlloc@16\nVirtualFree@12\nSetFilePointer@16\nGetModuleHandleA@4\n' > $B/kernel32.def
llvm-dlltool -m i386 -k -d $B/kernel32.def -l $B/kernel32.lib
printf 'LIBRARY USER32.dll\nEXPORTS\nLoadMenuIndirectA@4\n' > $B/user32.def
llvm-dlltool -m i386 -k -d $B/user32.def -l $B/user32.lib
CC="clang --target=i686-pc-windows-msvc -march=pentium $HOOK_CFLAGS -O2 -ffreestanding -fno-builtin -nostdlib -Wall -I$B"
OBJ=""
for f in main names log exepatch datafiles text rsrc layout; do $CC -c $f.c -o $B/$f.o; OBJ="$OBJ $B/$f.o"; done
lld-link /dll /nodefaultlib /entry:DllMain /machine:x86 /subsystem:windows,4.0 /osversion:4.0 /def:exports.def /out:$B/KOEIDSND.DLL $OBJ $B/kernel32.lib $B/user32.lib
echo built build/KOEIDSND.DLL
