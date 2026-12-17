@echo off
title Kuzmix AI - Offline APK Build
cd /d "%~dp0"

echo ==================================================
echo   Kuzmix AI - Building debug APK (offline mode)
echo ==================================================
echo.
echo This can take several minutes. Please leave this
echo window open until you see BUILD SUCCESSFUL.
echo.

call gradlew.bat --offline assembleDebug
if errorlevel 1 (
    echo.
    echo Offline build could not run ^(a dependency is missing
    echo from the local cache^). Retrying with internet enabled...
    echo.
    call gradlew.bat assembleDebug
)

if errorlevel 1 (
    echo.
    echo ==================================================
    echo   BUILD FAILED
    echo   Scroll up to see the error messages.
    echo ==================================================
    pause
    exit /b 1
)

echo.
echo ==================================================
echo   BUILD SUCCESSFUL
echo ==================================================
echo.

if exist "app\build\outputs\apk\debug\app-debug.apk" (
    copy /y "app\build\outputs\apk\debug\app-debug.apk" "kuzmix ai v2.apk" >nul
    echo APK saved to:
    echo   %~dp0app\build\outputs\apk\debug\app-debug.apk
    echo.
    echo Also copied to:
    echo   %~dp0kuzmix ai v2.apk
    echo.
    explorer "%~dp0app\build\outputs\apk\debug"
)

pause
