# Skrip build 1-perintah untuk membangun binary mandiri bin\mohede.exe (C++23, static)
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$BinDir = Join-Path $Root "bin"
$Src = Join-Path $PSScriptRoot "mohede_main.cpp"
$Out = Join-Path $BinDir "mohede.exe"

if (-not (Test-Path $BinDir)) {
    New-Item -ItemType Directory -Path $BinDir | Out-Null
}

Write-Host "Membangun Mohede v3.0.0 Native Standalone CLI -> $Out ..."
# Jangan menautkan langsung ke binary yang mungkin masih dipakai oleh run atau build.
$Temp = Join-Path $BinDir ("mohede-" + [Guid]::NewGuid().ToString("N") + ".exe")
& g++ -O3 -std=c++23 -static -pthread -Wall -Wextra "-Wl,--stack,16777216" "-I$PSScriptRoot" -o $Temp $Src -lpsapi -lshell32 -luser32 -lgdi32 -lopengl32 -lwinhttp -lws2_32
if ($LASTEXITCODE -ne 0) { throw "Kompilasi gagal (exit code $LASTEXITCODE)." }
if (Test-Path -LiteralPath $Out) {
    $Backup = $Temp + ".bak"
    for ($i = 0; $i -lt 120; ++$i) {
        try {
            [IO.File]::Replace($Temp, $Out, $Backup)
            break
        } catch [IO.IOException], [UnauthorizedAccessException] {
            if ($i -eq 119) { throw "Tutup CLI lama. Binary baru masih tersedia di $Temp. $_" }
            Start-Sleep -Milliseconds 500
        }
    }
    Remove-Item -LiteralPath $Backup
} else {
    [IO.File]::Move($Temp, $Out)
}

$SizeMB = [Math]::Round(((Get-Item $Out).Length / 1MB), 2)
Write-Host "Sukses! Binary mandiri siap: $Out ($SizeMB MB)"
