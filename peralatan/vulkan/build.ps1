# Peralatan pengembangan Windows x64. Renderer yang sudah dibangun hanya butuh Vulkan.
$ErrorActionPreference='Stop'
$root=Split-Path (Split-Path $PSScriptRoot)
$work=Join-Path $root '.mohede_build\vulkan'
New-Item -ItemType Directory -Path "$work\vulkan" -Force | Out-Null
Push-Location $work
try {
    foreach($n in 'vulkan_core.h','vk_platform.h'){
        if(!(Test-Path "vulkan/$n")){
            Invoke-WebRequest "https://raw.githubusercontent.com/KhronosGroup/Vulkan-Headers/v1.2.198/include/vulkan/$n" -OutFile "vulkan/$n"
        }
    }
    if(!(Test-Path 'node_modules/@webgpu/glslang')){
        npm install --prefix . --ignore-scripts --no-fund --no-audit @webgpu/glslang@0.0.15
        if($LASTEXITCODE){throw 'glslang gagal'}
    }
    node -e "require('@webgpu/glslang')().then(g=>{let fs=require('fs');let b=g.compileGLSL(fs.readFileSync('../../peralatan/vulkan/robot.comp','utf8'),'compute');fs.writeFileSync('shader.inc','static const uint32_t shader[]={'+Array.from(b).join(',')+'};')})"
    if($LASTEXITCODE){throw 'Shader tidak valid'}
    $source=Join-Path $PSScriptRoot 'penampil.cpp'
    $functions=[regex]::Matches((Get-Content $source -Raw),'\bvk[A-Z]\w+(?=\()') | ForEach-Object { $_.Value } | Sort-Object -Unique
    Set-Content -Path vulkan.def -Value (@('LIBRARY vulkan-1.dll','EXPORTS')+$functions) -Encoding ascii
    dlltool -d vulkan.def -l libvulkan.a
    if($LASTEXITCODE){throw 'dlltool gagal'}
    New-Item -ItemType Directory -Force -Path "$root\dist" | Out-Null
    g++ -std=c++23 -O3 -Wall -static -I. $source libvulkan.a -lgdi32 -luser32 -o "$root\dist\mohede-vulkan.exe"
    if($LASTEXITCODE){throw 'Build Vulkan gagal'}
} finally {Pop-Location}
