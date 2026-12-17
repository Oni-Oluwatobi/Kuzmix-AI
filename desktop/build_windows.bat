@echo off
title Kuzmix AI - Desktop (Windows) Build
cd /d "%~dp0.."

echo ==================================================
echo   Kuzmix AI - building the Windows desktop app
echo ==================================================
echo.
echo Bundling the offline knowledge core (~119 MB).
echo This takes a few minutes the first time.
echo.

python -m PyInstaller --noconfirm --clean --windowed ^
    --name "Kuzmix AI" ^
    --add-data "app\src\main\assets\kuzmix_knowledge.sqlite;assets" ^
    --add-data "desktop\bin_sd\sd;bin_sd\sd" ^
    desktop\kuzmix_desktop.py

if errorlevel 1 (
    echo.
    echo BUILD FAILED - see the messages above.
    pause
    exit /b 1
)

:: PyInstaller 6 flattens --add-data destinations in onedir layouts, so make
:: sure the database sits where the app looks for it (_internal\assets).
set "APPDIR=dist\Kuzmix AI"
if not exist "%APPDIR%\_internal\assets" mkdir "%APPDIR%\_internal\assets"
copy /y "app\src\main\assets\kuzmix_knowledge.sqlite" "%APPDIR%\_internal\assets\kuzmix_knowledge.sqlite" >nul
if exist "%APPDIR%\kuzmix_knowledge.sqlite" del "%APPDIR%\kuzmix_knowledge.sqlite"

:: Launcher + zipped folder for sharing
copy /y "Kuzmix AI (Windows).bat" "%APPDIR%\Kuzmix AI (Windows).bat" >nul
if exist "kuzmix-ai-windows.zip" del "kuzmix-ai-windows.zip"
powershell -NoProfile -Command "Compress-Archive -Path '%APPDIR%\*' -DestinationPath 'kuzmix-ai-windows.zip' -CompressionLevel Optimal"

echo.
echo ==================================================
echo   BUILD SUCCESSFUL
echo ==================================================
echo.
echo Your app folder:
echo   %~dp0..\%APPDIR%
echo Share-ready zip:
echo   %~dp0..\kuzmix-ai-windows.zip
echo.
echo IMPORTANT: run "Kuzmix AI.exe" from inside its folder.
echo Do not move the .exe away from _internal\ or it will not start.
echo.
explorer "%~dp0..\%APPDIR%"
pause
