#!/bin/sh
# Uji image yang sudah dibuat, termasuk penggunaan berkas dari luar kontainer.
set -eu
image=$1
uji() {
    docker run --rm --network none --read-only --tmpfs /tmp:rw,nosuid,nodev \
        --cap-drop=ALL --security-opt=no-new-privileges "$image" "$@"
}
uji | grep -F "siapkan -> uji -> kemas (8 menit)"
uji versi | grep -F 'Mohede 3.4.0'
uji mandiri --uji -o /tmp/kompiler.cjs | grep -F 'Dua generasi identik'
uji jalan /opt/mohede/tests/mandiri.mhd | grep -F 'Pustaka mandiri lulus'
uji run /opt/mohede/examples/34_alur.mhd | grep -F '10 menit'
uji run /opt/mohede/examples/35_tabel.mhd | grep -F '001 Kopi'
docker run --rm --network none --read-only --entrypoint sh "$image" -ec '
    test "$(id -u)" -ne 0
    test ! -f /opt/mohede/mohede_mandiri/benih.cjs
    test ! -e /usr/lib/libstdc++.so.6
    for alat in python python3 g++ c++ gcc clang node npm; do
        if command -v "$alat"; then
            echo "Image akhir masih menyertakan $alat" >&2
            exit 1
        fi
    done
'
docker run --rm --network none --read-only --tmpfs /tmp:rw,nosuid,nodev \
    --entrypoint sh "$image" -ec '
    cd /opt/mohede/mohede_mandiri
    mohede bangun kompiler.mhd -o /tmp/satu.cjs
    qjs --std /tmp/satu.cjs bangun kompiler.mhd -o /tmp/dua.cjs
    cmp mohede.cjs /tmp/satu.cjs
    cmp /tmp/satu.cjs /tmp/dua.cjs
    qjs --std /tmp/dua.cjs jalan /opt/mohede/tests/mandiri.mhd
'
work=$(mktemp -d)
trap 'rm -f "$work/program saya.mhd"; rmdir "$work"' EXIT
chmod 755 "$work"
printf '%s\n' 'tugas kuadrat(n) { kembalikan n * n }' 'cetak(kuadrat(7))' > "$work/program saya.mhd"
docker run --rm --network none --read-only --mount "type=bind,src=$work,dst=/kerja,readonly" \
    "$image" run 'program saya.mhd' | grep -Fx '49'
printf '%s\n' 'buat n = ' > "$work/program saya.mhd"
if docker run --rm --network none --read-only --mount "type=bind,src=$work,dst=/kerja,readonly" \
    "$image" run 'program saya.mhd'; then
    echo 'Program salah seharusnya ditolak.' >&2
    exit 1
fi
