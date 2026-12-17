@echo off
title Kuzmix AI
set "EXE=%LOCALAPPDATA%\Programs\Kuzmix AI\Kuzmix AI.exe"

if not exist "%EXE%" goto :notinstalled
start "" "%EXE%"
exit /b 0

:notinstalled
echo ==================================================
echo   Kuzmix AI is not installed yet
echo ==================================================
echo.
echo Run the installer first:
echo   dist\Kuzmix AI Setup.exe
echo.
pause
exit /b 1
