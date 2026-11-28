# Создаёт ярлык osu! Studio PRO на рабочем столе для портативной сборки (dist\osu_studio).
# Запускается через create_shortcut.bat. Для установленной программы ярлык создаёт установщик.
param(
    [string]$Target = ""
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
if (-not $Target) {
    $Target = Join-Path $root "dist\osu_studio\osu_studio.exe"
}
if (-not (Test-Path -LiteralPath $Target)) {
    Write-Host "Не найден osu_studio.exe: $Target" -ForegroundColor Red
    Write-Host "Сначала соберите программу: build_exe.bat"
    exit 1
}

$desktop = [Environment]::GetFolderPath("Desktop")
$linkPath = Join-Path $desktop "osu! Studio PRO.lnk"
$shell = New-Object -ComObject WScript.Shell
$link = $shell.CreateShortcut($linkPath)
$link.TargetPath = (Resolve-Path -LiteralPath $Target).Path
$link.WorkingDirectory = Split-Path -Parent $link.TargetPath
$link.Description = "osu! Studio PRO"
$link.IconLocation = "$($link.TargetPath),0"
$link.Save()
Write-Host "Ярлык создан: $linkPath" -ForegroundColor Green
