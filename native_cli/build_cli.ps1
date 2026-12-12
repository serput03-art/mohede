# Skrip build 1-perintah untuk membangun binary mandiri bin\mohede.exe (C++23, static)
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$BinDir = Join-Path $Root "bin"
$Src = Join-Path $PSScriptRoot "mohede_main.cpp"
$Out = Join-Path $BinDir "mohede.exe"

if (-not (Test-Path $BinDir)) {
    New-Item -ItemType Directory -Path $BinDir | Out-Null
}

Write-Host "Membangun Mohede v2.2.0 Native Standalone CLI -> $Out ..."
& g++ -O3 -std=c++23 -static -pthread -Wall -Wextra "-I$PSScriptRoot" -o $Out $Src -lpsapi -lshell32
if ($LASTEXITCODE -ne 0) {
    Write-Error "Kompilasi bin\mohede.exe gagal (exit code $LASTEXITCODE)."
    exit $LASTEXITCODE
}

$SizeMB = [Math]::Round(((Get-Item $Out).Length / 1MB), 2)
Write-Host "Sukses! Binary mandiri siap: $Out ($SizeMB MB)"
