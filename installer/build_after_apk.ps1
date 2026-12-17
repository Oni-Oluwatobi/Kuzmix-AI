$ErrorActionPreference = "Continue"
Set-Location (Split-Path $PSScriptRoot -Parent)
try { Start-Transcript -Path "pipelineG.log" -Append | Out-Null } catch { }

Write-Host "Waiting for the APK build..."
while ($true) {
    if (Test-Path "apk-v5.log") {
        if (Select-String -Path "apk-v5.log" -Pattern "BUILD (SUCCESSFUL|FAILED)" -Quiet) { break }
    }
    Start-Sleep -Seconds 30
}
Write-Host "APK stage done, starting Windows build."

$ErrorActionPreference = "Continue"

Write-Host "[1/3] Desktop app (onedir)..."
& python -m PyInstaller --noconfirm --clean --windowed --name "Kuzmix AI" `
    --icon "installer\kuzmix.ico" `
    --add-data "app\src\main\assets\kuzmix_knowledge.sqlite;assets" `
    "desktop\kuzmix_desktop.py" *> "win-app.log"
if ($LASTEXITCODE -ne 0) { Write-Host "FAILED app build"; Get-Content win-app.log -Tail 20; exit 1 }

$appDir = "dist\Kuzmix AI"
New-Item -ItemType Directory -Force -Path "$appDir\_internal\assets" | Out-Null
Copy-Item "app\src\main\assets\kuzmix_knowledge.sqlite" "$appDir\_internal\assets\kuzmix_knowledge.sqlite" -Force
Remove-Item "$appDir\kuzmix_knowledge.sqlite" -Force -ErrorAction SilentlyContinue
Copy-Item "installer\kuzmix.ico" "$appDir\kuzmix.ico" -Force
Write-Host "app built"

Write-Host "[2/3] Uninstaller..."
& python -m PyInstaller --noconfirm --clean --onefile --windowed --name "Uninstall Kuzmix AI" `
    --icon "installer\kuzmix.ico" "installer\uninstaller.py" *> "win-uninst.log"
if ($LASTEXITCODE -eq 0) {
    Copy-Item "dist\Uninstall Kuzmix AI.exe" "$appDir\Uninstall Kuzmix AI.exe" -Force
    Write-Host "uninstaller built"
}

Write-Host "[3/3] Setup..."
& python -m PyInstaller --noconfirm --clean --onefile --windowed --name "Kuzmix AI Setup" `
    --icon "installer\kuzmix.ico" `
    --add-data "$appDir;payload" `
    --add-data "installer\kuzmix.ico;." `
    "installer\installer.py" *> "win-setup.log"
if ($LASTEXITCODE -ne 0) { Write-Host "FAILED setup"; Get-Content win-setup.log -Tail 20; exit 1 }

Get-Item "dist\Kuzmix AI Setup.exe" | Select-Object Name, @{n="MB";e={[math]::Round($_.Length/1MB,1)}}, LastWriteTime
Write-Host "WINDOWS BUILD DONE"
