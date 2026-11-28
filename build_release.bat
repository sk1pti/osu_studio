@echo off
REM Релизная сборка osu! Studio: проверки, тесты, exe, установщик, контрольная сумма.
REM Использование:
REM   build_release.bat          — полная сборка, результат в dist\release
REM   build_release.bat clean    — удалить промежуточные файлы сборки (установщик остаётся)
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set NOPAUSE=1

if /i "%~1"=="clean" goto clean

echo === 1. Проверка релиза (версии, личные данные, обязательные файлы)
python tools\release_check.py
if errorlevel 1 goto fail

echo === 2. Тесты
python -m pytest -q studio_pro\tests
if errorlevel 1 goto fail
python -m pytest -q tests_server
if errorlevel 1 goto fail

echo === 3. Сборка программы и установщика
call build_exe.bat
if errorlevel 1 goto fail

for /f "delims=" %%v in ('python -c "from studio_pro.config import APP_VERSION; print(APP_VERSION)"') do set APPVER=%%v
set SETUP=dist\installer\osu_studio_setup_%APPVER%.exe
if not exist "%SETUP%" goto no_setup

echo === 4. Выпуск в dist\release
if not exist dist\release mkdir dist\release
copy /y "%SETUP%" dist\release\ >nul
python tools\make_source_zip.py dist\release
if errorlevel 1 goto fail
python make_manifest.py "%SETUP%" --version %APPVER% --url https://github.com/sk1pti/osu_studio/releases/download/v%APPVER%/osu_studio_setup_%APPVER%.exe --out dist\release\latest.json
if errorlevel 1 goto fail
certutil -hashfile "%SETUP%" SHA256 > dist\release\SHA256.txt
certutil -hashfile "dist\release\osu_studio_source_%APPVER%.zip" SHA256 >> dist\release\SHA256.txt

echo.
echo ГОТОВО:
echo   установщик:      dist\release\osu_studio_setup_%APPVER%.exe
echo   исходный код:     dist\release\osu_studio_source_%APPVER%.zip
echo Контрольная сумма: dist\release\SHA256.txt
goto end

:no_setup
echo Установщик не собран. Установите Inno Setup 6 (https://jrsoftware.org/isinfo.php) и запустите снова.
goto fail

:clean
rmdir /s /q build 2>nul
rmdir /s /q dist\osu_studio 2>nul
echo Промежуточные файлы удалены. Установщик в dist\release сохранён.
goto end

:fail
echo.
echo СБОРКА ОСТАНОВЛЕНА. Смотрите сообщение выше.
endlocal
exit /b 1

:end
endlocal
exit /b 0
