@echo off
REM Локальный просмотр сайта osu! Studio: поднимает статический сервер на 127.0.0.1:8080.
REM Только для теста и показа визуала. Закройте окно, чтобы остановить сервер.
chcp 65001 >nul
setlocal
cd /d "%~dp0"

set PY=python
where python >nul 2>nul
if errorlevel 1 (
  where py >nul 2>nul
  if errorlevel 1 (
    echo Python не найден. Установите Python 3.10+ с галочкой "Add python.exe to PATH".
    pause
    exit /b 1
  )
  set PY=py -3
)

set PORT=8080
echo Сайт откроется на http://127.0.0.1:%PORT%/
echo Для остановки закройте это окно или нажмите Ctrl+C.
start "" cmd /c "timeout /t 2 /nobreak >nul & start http://127.0.0.1:%PORT%/"
%PY% -m http.server %PORT% --bind 127.0.0.1
pause
