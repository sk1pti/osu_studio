@echo off
REM Создаёт ярлык osu! Studio PRO на рабочем столе (для портативной сборки dist\osu_studio).
chcp 65001 >nul
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\create_desktop_shortcut.ps1"
echo.
pause
