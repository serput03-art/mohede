# QuickJS untuk salinan proyek ini. Tidak mengubah PATH atau pengaturan sistem.
$ErrorActionPreference = 'Stop'
if (-not [Environment]::Is64BitOperatingSystem) { throw 'Diperlukan Windows x64.' }
$akar = Split-Path -Parent $PSScriptRoot
$bin = Join-Path $akar 'bin'
$tujuan = Join-Path $bin 'quickjs-mandiri'
$mesin = Join-Path $tujuan 'qjs.exe'
$benih = Join-Path $akar 'mohede_mandiri\benih.cjs'
if (-not (Test-Path -LiteralPath $benih -PathType Leaf)) { throw "Benih tidak ditemukan di $akar" }
if (-not (Test-Path -LiteralPath $mesin -PathType Leaf)) {
    $nama = 'quickjs-win-x86_64-2026-06-04.zip'
    $sha = '8D10E75796656F49A3797E2C14465BD67C1F085DBA505CF0C8D8A14BF5B19CB4'
    New-Item -ItemType Directory -Force -Path $bin | Out-Null
    $arsip = Join-Path $bin ([Guid]::NewGuid().ToString('N') + '.zip')
    try {
        Invoke-WebRequest -Uri "https://bellard.org/quickjs/binary_releases/$nama" -UseBasicParsing -OutFile $arsip
        if ((Get-FileHash -Algorithm SHA256 -LiteralPath $arsip).Hash -ne $sha) {
            throw 'Arsip QuickJS berbeda dari versi teruji. Pemasangan dibatalkan.'
        }
        Expand-Archive -LiteralPath $arsip -DestinationPath $tujuan
    } finally {
        if (Test-Path -LiteralPath $arsip) { Remove-Item -LiteralPath $arsip }
    }
}
& $mesin --std $benih mandiri --uji
if ($LASTEXITCODE) { throw 'Pengujian kompiler gagal.' }
Write-Output "Siap. Jalankan .\mohede.cmd versi dari $akar"
