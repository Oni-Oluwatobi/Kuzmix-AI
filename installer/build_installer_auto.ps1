# Builds the Windows installer once the desktop app rebuild finishes.
$ErrorActionPreference = "Continue"
Set-Location (Split-Path $PSScriptRoot -Parent)

$log = "desktop-build3.log"
Write-Host "Waiting for the desktop app rebuild..."
while ($true) {
    if (Test-Path $log) {
        $txt = Get-Content $log -Raw
        if ($txt -match "EXIT=") { break }
    }
    Start-Sleep -Seconds 30
}
Write-Host "Desktop rebuild finished."

$appDir = "dist\Kuzmix AI"
if (-not (Test-Path "$appDir\Kuzmix AI.exe")) {
    Write-Host "ERROR: desktop app missing"
    exit 1
}

# Put the knowledge DB where the app looks for it.
New-Item -ItemType Directory -Force -Path "$appDir\_internal\assets" | Out-Null
Copy-Item "app\src\main\assets\kuzmix_knowledge.sqlite" "$appDir\_internal\assets\kuzmix_knowledge.sqlite" -Force
Remove-Item "$appDir\kuzmix_knowledge.sqlite" -Force -ErrorAction SilentlyContinue
Copy-Item "installer\kuzmix.ico" "$appDir\kuzmix.ico" -Force

# Sanity: app still starts
$env:QT_QPA_PLATFORM = "offscreen"
$p = Start-Process -FilePath "$appDir\Kuzmix AI.exe" -PassThru
Start-Sleep -Seconds 10
if ($p.HasExited) {
    Write-Host "WARNING: app exited during smoke test (code $($p.ExitCode))"
} else {
    Write-Host "Smoke test OK"
    Stop-Process -Id $p.Id -Force
}
Remove-Item Env:QT_QPA_PLATFORM -ErrorAction SilentlyContinue

Write-Host "[1/2] Building uninstaller..."
& python -m PyInstaller --noconfirm --clean --onefile --windowed `
    --name "Uninstall Kuzmix AI" --icon "installer\kuzmix.ico" "installer\uninstaller.py" *> "installer-uninst.log"
if ($LASTEXITCODE -ne 0) { Write-Host "FAILED: uninstaller"; Get-Content installer-uninst.log -Tail 20; exit 1 }
Copy-Item "dist\Uninstall Kuzmix AI.exe" "$appDir\Uninstall Kuzmix AI.exe" -Force

Write-Host "[2/2] Building setup..."
& python -m PyInstaller --noconfirm --clean --onefile --windowed `
    --name "Kuzmix AI Setup" --icon "installer\kuzmix.ico" `
    --add-data "$appDir;payload" `
    --add-data "installer\kuzmix.ico;." `
    "installer\installer.py" *> "installer-setup.log"
if ($LASTEXITCODE -ne 0) { Write-Host "FAILED: setup"; Get-Content installer-setup.log -Tail 25; exit 1 }

Get-Item "dist\Kuzmix AI Setup.exe" | Select-Object Name, @{n="MB";e={[math]::Round($_.Length/1MB,1)}}, LastWriteTime
Write-Host "DONE"
