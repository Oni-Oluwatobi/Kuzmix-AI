@echo off
cd /d "%~dp0.."
set ICON=installer\kuzmix.ico
set DB=app\src\main\assets\kuzmix_knowledge.sqlite
set APPDIR=dist\Kuzmix AI

echo [1/3] app...
python -m PyInstaller --noconfirm --clean --windowed --name "Kuzmix AI" --icon "%ICON%" --add-data "%DB%;assets" --add-data "desktop\bin_sd\sd;bin_sd\sd" desktop\kuzmix_desktop.py > win-app3.log 2>&1
if errorlevel 1 exit /b 1

if not exist "%APPDIR%\_internal\assets" mkdir "%APPDIR%\_internal\assets"
copy /y "%DB%" "%APPDIR%\_internal\assets\kuzmix_knowledge.sqlite" >nul
copy /y "%ICON%" "%APPDIR%\kuzmix.ico" >nul
if exist "%APPDIR%\kuzmix_knowledge.sqlite" del "%APPDIR%\kuzmix_knowledge.sqlite"

echo [2/3] uninstaller...
python -m PyInstaller --noconfirm --clean --onefile --windowed --name "Uninstall Kuzmix AI" --icon "%ICON%" installer\uninstaller.py > win-uninst3.log 2>&1
if errorlevel 1 exit /b 1
copy /y "dist\Uninstall Kuzmix AI.exe" "%APPDIR%\Uninstall Kuzmix AI.exe" >nul

echo [3/3] setup...
python -m PyInstaller --noconfirm --clean --onefile --windowed --name "Kuzmix AI Setup" --icon "%ICON%" --add-data "%APPDIR%;payload" --add-data "%ICON%;." installer\installer.py > win-setup3.log 2>&1
if errorlevel 1 exit /b 1

echo DONE > win-build-done.txt
