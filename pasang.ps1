# Instalasi per pengguna. Mendukung ZIP portabel dan checkout sumber.
param(
    [string]$Tujuan = (Join-Path $env:LOCALAPPDATA 'Programs\Mohede'),
    [switch]$TambahPath,
    [switch]$DariSumber,
    [switch]$DenganAkal
)
$ErrorActionPreference = 'Stop'
if ($DenganAkal) {
    foreach ($berkas in @('mohede.py', 'mohede\akal_api.py', 'mohede\templat\ai\utama.mhd')) {
        if (!(Test-Path -LiteralPath (Join-Path $PSScriptRoot $berkas) -PathType Leaf)) {
            throw 'Gunakan paket lengkap Mohede untuk memasang Akal.'
        }
    }
    if (!(Get-Command python -CommandType Application -ErrorAction SilentlyContinue)) {
        throw 'Akal memerlukan python 3.10+ pada PATH.'
    }
    & python -c 'import sys; sys.exit(sys.version_info < (3, 10))'
    if ($LASTEXITCODE -ne 0) { throw 'Akal memerlukan Python 3.10 atau lebih baru.' }
}
$src = Join-Path $PSScriptRoot 'bin\mohede.exe'
if ($DariSumber -or !(Test-Path -LiteralPath $src -PathType Leaf)) {
    & (Join-Path $PSScriptRoot 'native_cli\build_cli.ps1')
    if ($LASTEXITCODE -ne 0) { throw 'Build Mohede gagal' }
}
$versi = & $src versi --tanpa-python
if ($LASTEXITCODE -ne 0 -or $versi -notlike 'Mohede *') { throw 'CLI tidak valid' }
$dir = [IO.Path]::GetFullPath($Tujuan)
[IO.Directory]::CreateDirectory($dir) | Out-Null
$exe = Join-Path $dir 'mohede.exe'
if ($src -ne $exe) { Copy-Item -LiteralPath $src -Destination $exe -Force }
if ($dir -ne $PSScriptRoot) {
    foreach ($rel in @('mohede_mandiri\kompiler.mhd', 'mohede_mandiri\benih.cjs',
                        'peralatan\mandiri.cjs', 'pustaka\Alur.mhd', 'pustaka\Tabel.mhd')) {
        $berkas = Join-Path $PSScriptRoot $rel
        if (Test-Path -LiteralPath $berkas -PathType Leaf) {
            $tujuanBerkas = Join-Path $dir $rel
            [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($tujuanBerkas)) | Out-Null
            Copy-Item -LiteralPath $berkas -Destination $tujuanBerkas -Force
        }
    }
}
if ($DenganAkal -and $dir -ne $PSScriptRoot) {
    # Salin hanya runtime dan templat bawaan, tanpa cache atau model pengguna.
    foreach ($pola in @('mohede.py', 'mohede\*.py', 'mohede\*.hpp',
                         'mohede\templat\ai\*.mhd', 'mohede\templat\ai\README.md',
                         'mohede\gim3d\*.py', 'mohede\gim3d\*.js', 'mohede\gim3d\LICENSE.three',
                         'mohede\gim3d\android\*.java', 'mohede\gim3d\android\*.xml',
                         'mohede\gim3d\android\res\drawable\*.xml')) {
        $subdir = [IO.Path]::GetDirectoryName($pola)
        $asal = [IO.Path]::Combine($PSScriptRoot, $subdir)
        $tujuanModul = [IO.Path]::Combine($dir, $subdir)
        [IO.Directory]::CreateDirectory($tujuanModul) | Out-Null
        Get-ChildItem -LiteralPath $asal -File -Filter ([IO.Path]::GetFileName($pola)) |
            ForEach-Object {
                Copy-Item -LiteralPath $_.FullName -Destination $tujuanModul -Force
            }
    }
    Write-Output 'Akal siap. Coba mohede init asisten --template ai'
}
$cmd = Join-Path $dir 'jalan.kode.cmd'
Set-Content -LiteralPath $cmd -Encoding ASCII -Value @('@echo off','"%~dp0mohede.exe" %*')
if ($TambahPath) {
    $lama = [Environment]::GetEnvironmentVariable('Path','User')
    if ($dir -notin ($lama -split ';')) {
        $baru = if ($lama) { $lama.TrimEnd(';') + ';' + $dir } else { $dir }
        [Environment]::SetEnvironmentVariable('Path',$baru,'User')
    }
    Write-Output 'Buka terminal baru untuk menggunakan mohede dan jalan.kode.'
}
Write-Output "$versi terpasang di $dir"
