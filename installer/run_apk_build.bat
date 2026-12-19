@echo off
cd /d "%~dp0.."
call gradlew.bat --offline assembleDebug --no-daemon --max-workers=1 > apk-v21.log 2>&1
echo EXIT=%ERRORLEVEL% >> apk-v21.log
