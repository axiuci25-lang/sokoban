# 一键构建：Rust 核心 release → PyInstaller 单文件 exe
# 用法（在 sokoban 目录）： powershell -File build.ps1
$ErrorActionPreference = 'Stop'
$P = $PSScriptRoot

# 需要带 Tcl/Tk 的 Python（tkinter 才能工作）；没有就用 PATH 里的 python
$py = 'C:\Program Files\Python313\python.exe'
if (-not (Test-Path $py)) { $py = 'python' }
# 本机环境默认 PYTHONNOUSERSITE=1（--user 安装的 PyInstaller 会找不到），这里临时清掉
Remove-Item Env:PYTHONNOUSERSITE -ErrorAction SilentlyContinue

Write-Host '[1/2] cargo build --release ...'
Push-Location (Join-Path $P 'core')
try { cargo build --release } finally { Pop-Location }

Write-Host '[2/2] PyInstaller 单文件打包 ...'
& $py -m PyInstaller --noconfirm --clean --onefile --windowed --name '推箱子' `
    --add-data "$P\levels;levels" `
    --add-binary "$P\core\target\release\sokoban_core.exe;." `
    --distpath "$P\dist" --workpath "$P\build" --specpath "$P\build" `
    "$P\app\main.py"
Write-Host ('完成：' + (Join-Path $P 'dist\推箱子.exe'))