@echo off
REM Сборка osu_studio на Windows. Запускать из папки проекта (двойной клик или из cmd).
chcp 65001 >nul
setlocal

REM Ищем Python: сначала python, затем лаунчер py
set PY=python
where python >nul 2>nul
if errorlevel 1 (
  where py >nul 2>nul
  if errorlevel 1 (
    echo Python не найден. Установите Python 3.10-3.12 с галочкой "Add python.exe to PATH".
    goto :error
  )
  set PY=py -3
)

%PY% -m venv .venv || goto :error
call .venv\Scripts\activate.bat || goto :error
python -m pip install --upgrade pip || goto :error
python -m pip install -r requirements.txt pyinstaller || goto :error
python -m PyInstaller --noconfirm --clean build_exe.spec || goto :error

for /f "delims=" %%v in ('python -c "from studio_pro.config import APP_VERSION; print(APP_VERSION)"') do set APPVER=%%v
echo Версия сборки: %APPVER%

set ISCC="%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist %ISCC% (
  %ISCC% /DAppVersion=%APPVER% installer\osu_studio.iss || goto :error
  echo Установщик: dist\installer\osu_studio_setup_%APPVER%.exe
) else (
  echo.
  echo ============================================================
  echo Установщик НЕ собран: не найден Inno Setup 6.
  echo Программа собрана в папку dist\osu_studio\ ^(запускается osu_studio.exe^).
  echo Чтобы получить установщик setup.exe:
  echo   1. Скачайте Inno Setup 6 ^(бесплатно^): https://jrsoftware.org/isinfo.php
  echo   2. Установите его, затем запустите build_exe.bat ещё раз.
  echo ============================================================
)
echo.
echo Готово.
if not "%NOPAUSE%"=="1" pause
exit /b 0

:error
echo.
echo Сборка не удалась. Смотрите сообщения выше.
if not "%NOPAUSE%"=="1" pause
exit /b 1
