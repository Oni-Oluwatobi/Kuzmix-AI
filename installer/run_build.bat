@echo off
cd /d "%~dp0.."
powershell -NoProfile -ExecutionPolicy Bypass -File "installer\build_after_apk.ps1" > pipelineG.log 2>&1
