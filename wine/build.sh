#!/bin/bash
# CK4MM.DLL -> dump/test/game, M.EXE (ckmsg.c) -> dump/test/prefix (clang + lld, Wine's headers and import libraries)
set -e
cd "$(dirname "$0")"; OUT=../dump/test/game; L=/usr/lib/wine/i386-windows; T=$(mktemp -d)
clang --target=i686-windows-gnu -O2 -ffreestanding -fno-builtin -nostdinc -isystem $(clang -print-resource-dir)/include -isystem /usr/include/wine/msvcrt -isystem /usr/include/wine/windows -c ck4mm.c -o $T/a.o
ld.lld -m i386pe --kill-at --shared -e _DllMain@12 -o $OUT/CK4MM.DLL $T/a.o ck4mm.def $L/libwinmm.a $L/libuser32.a $L/libkernel32.a
clang --target=i686-windows-gnu -O2 -ffreestanding -fno-builtin -nostdinc -isystem $(clang -print-resource-dir)/include -isystem /usr/include/wine/msvcrt -isystem /usr/include/wine/windows -c ckmsg.c -o $T/m.o
ld.lld -m i386pe --subsystem console -e _start@0 -o ../dump/test/prefix/drive_c/KOEI/M.EXE $T/m.o $L/libuser32.a $L/libkernel32.a
rm -r "$T"
