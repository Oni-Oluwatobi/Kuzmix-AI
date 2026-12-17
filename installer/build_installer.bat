@echo off
title Kuzmix AI - Build Windows Setup
cd /d "%~dp0.."

echo ==================================================
echo   Kuzmix AI - Windows installer (.exe setup)
echo ==================================================
echo.

if not exist "dist\Kuzmix AI\Kuzmix AI.exe" (
    echo The desktop app is not built yet.
    echo Run desktop\build_windows.bat first.
    echo.
    pause
    exit /b 1
)

echo [1/2] Building the uninstaller...
python -m PyInstaller --noconfirm --clean --onefile --windowed ^
    --name "Uninstall Kuzmix AI" ^
    --icon installer\kuzmix.ico ^
    installer\uninstaller.py
if errorlevel 1 goto :failed
if not exist "dist\Kuzmix AI" mkdir "dist\Kuzmix AI"
copy /y "dist\Uninstall Kuzmix AI.exe" "dist\Kuzmix AI\Uninstall Kuzmix AI.exe" >nul

echo.
echo [2/2] Building the setup program (this packs the whole app)...
python -m PyInstaller --noconfirm --clean --onefile --windowed ^
    --name "Kuzmix AI Setup" ^
    --icon installer\kuzmix.ico ^
    --add-data "dist\Kuzmix AI;payload" ^
    --add-data "installer\kuzmix.ico;." ^
    installer\installer.py
if errorlevel 1 goto :failed

echo.
echo ==================================================
echo   SETUP BUILT
echo ==================================================
echo.
echo   %~dp0..\dist\Kuzmix AI Setup.exe
echo.
echo Double-click it to install Kuzmix AI (Desktop + Start Menu
echo shortcuts, and an entry in Apps ^& Features).
echo.
explorer "%~dp0..\dist"
pause
exit /b 0

:failed
echo.
echo BUILD FAILED - see the messages above.
pause
exit /b 1
