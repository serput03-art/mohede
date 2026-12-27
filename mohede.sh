#!/bin/sh
# Peluncur saja. Pengolahan argumen dan pembangunan ada di kompiler.mhd.
set -eu
lokasi=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
if [ -f "$lokasi/mohede_mandiri/benih.cjs" ]; then
    mesin=$lokasi/mohede_mandiri/benih.cjs
elif [ -f "$lokasi/../share/mohede/mohede_mandiri/benih.cjs" ]; then
    mesin=$lokasi/../share/mohede/mohede_mandiri/benih.cjs
else
    mesin=/opt/mohede/mohede_mandiri/mohede.cjs
fi
if [ "$#" -eq 0 ]; then set -- bantuan; fi
exec qjs --std "$mesin" "$@"
