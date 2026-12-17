# Publishes the current build to a GitHub release.
# Usage:  powershell -File publish_release.ps1 -Tag v2.0.5 -Title "Kuzmix AI v2.0.5"
param(
    [string]$Tag = "v2.0.5",
    [string]$Title = "Kuzmix AI v2.0.5",
    [string]$NotesFile = "docs\release-notes-v2.0.5.md"
)

$ErrorActionPreference = "Stop"
$repo = "Oni-Oluwatobi/Kuzmix-AI"
$apk = "kuzmix ai v2.apk"

# 1. Copy the fresh APK to the publish name
Copy-Item "app\build\outputs\apk\debug\app-debug.apk" $apk -Force

# 2. Commit + push main (LFS endpoint is configured to github.com/info/lfs
#    because local DNS cannot resolve lfs.github.com)
git add -A
git commit -m "$Tag`: UI fixes, working notifications, real stats, My Projects tab" --allow-empty
git push origin main

# 3. Get a token from the Windows credential store
$env:GIT_TERMINAL_PROMPT = 0
$t = ("protocol=https`nhost=github.com`n`n" | git credential fill |
    Select-String '^password=').ToString().Substring(9)
$h = @{ Authorization = "Bearer $t"; Accept = "application/vnd.github+json" }

# 4. Create the release (idempotent: reuse if it already exists)
$rel = $null
try {
    $rel = Invoke-RestMethod -Headers $h -Uri "https://api.github.com/repos/$repo/releases/tags/$Tag"
    Write-Host "Release $Tag already exists (id $($rel.id)) - reusing it."
} catch {
    $notes = if (Test-Path $NotesFile) { Get-Content $NotesFile -Raw } else { "$Title debug build." }
    $body = @{
        tag_name = $Tag
        target_commitish = "main"
        name = $Title
        body = $notes
        draft = $false
        prerelease = $false
    } | ConvertTo-Json
    $rel = Invoke-RestMethod -Headers $h -Method Post `
        -Uri "https://api.github.com/repos/$repo/releases" `
        -Body $body -ContentType "application/json"
}
Write-Host "RELEASE_ID=$($rel.id)"

# 5. Upload the APK. uploads.github.com does not resolve on this network,
#    so resolve via 1.1.1.1 and pin with curl --resolve.
$ip = (Resolve-DnsName uploads.github.com -Server 1.1.1.1 |
    Where-Object Type -eq 'A' | Select-Object -First 1).IPAddress
$assetName = [uri]::EscapeDataString($apk)
curl.exe --silent --show-error --resolve "uploads.github.com:443:$ip" `
    -H "Authorization: Bearer $t" `
    -H "Content-Type: application/vnd.android.package-archive" `
    --data-binary "@$apk" -X POST `
    "https://uploads.github.com/repos/$repo/releases/$($rel.id)/assets?name=$assetName" `
    -o release-asset-resp.json -w "HTTP=%{response_code}`n"
Get-Content release-asset-resp.json -Raw | ConvertFrom-Json |
    Select-Object name, size, state, browser_download_url | Format-List

# 6. Optionally attach the Windows desktop build.
#    Only created when dist\Kuzmix AI exists (run desktop\build_windows.bat first).
$desktopDir = "dist\Kuzmix AI"
if (Test-Path "$desktopDir\Kuzmix AI.exe") {
    $zip = "kuzmix-ai-windows.zip"
    if (Test-Path $zip) { Remove-Item $zip -Force }
    Write-Host "Zipping Windows desktop build..."
    Compress-Archive -Path "$desktopDir\*" -DestinationPath $zip -CompressionLevel Optimal
    $zipName = [uri]::EscapeDataString($zip)
    curl.exe --silent --show-error --resolve "uploads.github.com:443:$ip" `
        -H "Authorization: Bearer $t" `
        -H "Content-Type: application/zip" `
        --data-binary "@$zip" -X POST `
        "https://uploads.github.com/repos/$repo/releases/$($rel.id)/assets?name=$zipName" `
        -o release-zip-resp.json -w "ZIP HTTP=%{response_code}`n"
    Get-Content release-zip-resp.json -Raw | ConvertFrom-Json |
        Select-Object name, size, state, browser_download_url | Format-List
}
