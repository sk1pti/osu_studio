@echo off
REM Собирает только установщик osu_studio_setup_X.Y.Z.exe. Без тестов и проверок релиза.
REM Нужен Python 3.10-3.12 и Inno Setup 6 (https://jrsoftware.org/isinfo.php).
REM Окно всегда ждёт нажатия в конце, чтобы текст ошибки не пропал.
chcp 65001 >nul
cd /d "%~dp0"
set NOPAUSE=1
call build_exe.bat
if errorlevel 1 goto fail

for /f "delims=" %%v in ('python -c "from studio_pro.config import APP_VERSION; print(APP_VERSION)"') do set APPVER=%%v
if exist "dist\installer\osu_studio_setup_%APPVER%.exe" (
  echo.
  echo Готово: dist\installer\osu_studio_setup_%APPVER%.exe
  pause
  exit /b 0
)
echo.
echo Установщик не создан. Установите Inno Setup 6 и запустите снова.

:fail
echo.
echo Сборка не выполнена. Смотрите сообщения выше.
pause
exit /b 1
