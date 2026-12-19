param([switch]$Pengembangan)
$ErrorActionPreference = 'Stop'
$tujuan = if ($Pengembangan) { 'Pengembangan' } else { 'Windows' }
Push-Location $PSScriptRoot
try {
    $dir = New-Item -ItemType Directory -Force -Path "Build/$tujuan"
    $tambahan = @()
    if ($Pengembangan) { $tambahan = @('--aset','pengembangan=Data/Pasang.csv') }
    python ../mohede.py build Sumber/utama.mhd --format gim3d -o "$dir/KotaPasang.html" @tambahan
    if ($LASTEXITCODE) { throw 'Kompilasi Mohede gagal' }
    node Uji/aturan.cjs "$dir/KotaPasang.html" --ekspor
    if ($LASTEXITCODE) { throw 'Uji aturan gagal' }
    if (-not $Pengembangan) {
        node Uji/masukan.cjs
        if ($LASTEXITCODE) { throw 'Uji masukan gagal' }
    }
    $csc = Join-Path $env:SystemRoot 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    if (-not (Test-Path -LiteralPath $csc)) { throw "HTML tersedia. csc .NET Framework 4 x64 tidak ditemukan." }
    & $csc /nologo /target:winexe /platform:x64 /optimize+ /reference:System.Windows.Forms.dll "/out:$dir/KotaPasang.exe" Windows\Pembuka.cs
    if ($LASTEXITCODE) { throw 'Kompilasi peluncur gagal' }
    Copy-Item -LiteralPath Windows/BACA.txt,../mohede/gim3d/LICENSE.three -Destination $dir
    if (-not $Pengembangan) {
        Compress-Archive -LiteralPath "$dir/KotaPasang.exe","$dir/KotaPasang.html","$dir/BACA.txt","$dir/LICENSE.three" -DestinationPath 'Build/KotaPasang-Windows.zip' -Force
    }
} finally {
    Pop-Location
}
