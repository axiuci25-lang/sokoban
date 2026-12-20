# 一键打 MSI 安装包（WiX v5 + WixToolset.UI.wixext）
# 用法（在 sokoban 目录）： powershell -File build_msi.ps1
# 首次使用：
#   dotnet tool install --global wix --version 5.0.2
#   cd installer; wix extension add WixToolset.UI.wixext/5.0.2
$ErrorActionPreference = 'Stop'
$P = $PSScriptRoot
$env:PATH = "$env:USERPROFILE\.dotnet\tools;" + $env:PATH

if (-not (Get-Command wix -ErrorAction SilentlyContinue)) {
    throw '没找到 wix 命令：先执行  dotnet tool install --global wix --version 5.0.2'
}
$exe = Join-Path $P 'dist\推箱子.exe'
if (-not (Test-Path $exe)) {
    throw '缺少 dist\推箱子.exe：先执行  powershell -File build.ps1'
}

Push-Location (Join-Path $P 'installer')
try {
    & wix build Product.wxs -ext WixToolset.UI.wixext -o '..\dist\推箱子-1.1.0.msi'
    if ($LASTEXITCODE -ne 0) { throw "wix build 失败（exit $LASTEXITCODE）" }
    Remove-Item '..\dist\推箱子-1.1.0.wixpdb' -Force -ErrorAction SilentlyContinue
} finally {
    Pop-Location
}
Write-Host ('完成：' + (Join-Path $P 'dist\推箱子-1.1.0.msi'))