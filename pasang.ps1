# Instalasi per pengguna. Mendukung ZIP portabel dan checkout sumber.
param(
    [string]$Tujuan = (Join-Path $env:LOCALAPPDATA 'Programs\Mohede'),
    [switch]$TambahPath,
    [switch]$DariSumber
)
$ErrorActionPreference = 'Stop'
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
