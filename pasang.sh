#!/bin/sh
# Jalankan dengan sh pasang.sh. PREFIX boleh diatur tanpa hak administrator.
set -eu
root=$(CDPATH= cd "$(dirname "$0")" && pwd)
bin=${PREFIX:-"$HOME/.local"}/bin
mkdir -p "$bin"
work=$(mktemp -d "$bin/.mohede.XXXXXXXX")
trap 'rm -f "$work/mohede" "$work/jalan.kode"; rmdir "$work"' EXIT
if [ -f "$root/native_cli/mohede_main.cpp" ]; then
    "${CXX:-c++}" -O3 -std=c++23 -pthread -Wall -Wextra "$root/native_cli/mohede_main.cpp" -o "$work/mohede"
else
    cp "$root/bin/mohede" "$work/mohede"
fi
chmod 755 "$work/mohede"
"$work/mohede" versi --tanpa-python
ln -s mohede "$work/jalan.kode"
for n in mohede jalan.kode; do
    if [ -d "$bin/$n" ]; then echo "Tujuan berupa direktori: $bin/$n" >&2; exit 1; fi
done
mv -f "$work/mohede" "$bin/mohede"
mv -f "$work/jalan.kode" "$bin/jalan.kode"
printf 'Terpasang di %s\n' "$bin"
case ":$PATH:" in
    *":$bin:"*) ;;
    *) printf 'Tambahkan direktori ini ke PATH di profil shell Anda.\n' ;;
esac
