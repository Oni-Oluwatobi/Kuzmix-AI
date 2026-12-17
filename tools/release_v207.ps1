$ErrorActionPreference = "Stop"
$repo = "Oni-Oluwatobi/Kuzmix-AI"
$tag = "v2.0.7"
$title = "Kuzmix AI v2.0.7"
$apk = "kuzmix ai v2.apk"
$notes = Get-Content "docs\release-notes-v2.0.6.md" -Raw -Encoding UTF8

$env:GIT_TERMINAL_PROMPT = 0
$t = ("protocol=https`nhost=github.com`n`n" | git credential fill |
    Select-String '^password=').ToString().Substring(9)
$h = @{ Authorization = "Bearer $t"; Accept = "application/vnd.github+json" }

$body = @{
    tag_name = $tag
    target_commitish = "main"
    name = $title
    body = $notes
    draft = $false
    prerelease = $false
} | ConvertTo-Json
$bytes = [System.Text.Encoding]::UTF8.GetBytes($body)

try {
    $rel = Invoke-RestMethod -Headers $h -Method Post -Uri "https://api.github.com/repos/$repo/releases" `
        -Body $bytes -ContentType "application/json; charset=utf-8"
    Write-Host "RELEASE_ID=$($rel.id) URL=$($rel.html_url)"
} catch {
    $resp = $_.Exception.Response
    if ($resp) {
        $sr = New-Object System.IO.StreamReader($resp.GetResponseStream())
        Write-Host "RELEASE_ERR: $($sr.ReadToEnd())"
    }
    # maybe already created
    $rel = Invoke-RestMethod -Headers $h -Uri "https://api.github.com/repos/$repo/releases/tags/$tag"
    Write-Host "REUSED_RELEASE_ID=$($rel.id)"
}

$ip = (Resolve-DnsName uploads.github.com -Server 1.1.1.1 |
    Where-Object Type -eq 'A' | Select-Object -First 1).IPAddress
if (-not $ip) { $ip = "140.82.121.13" }
$assetName = [uri]::EscapeDataString($apk)
curl.exe --silent --show-error --resolve "uploads.github.com:443:$ip" `
    -H "Authorization: Bearer $t" `
    -H "Content-Type: application/vnd.android.package-archive" `
    --data-binary "@$apk" -X POST `
    "https://uploads.github.com/repos/$repo/releases/$($rel.id)/assets?name=$assetName" `
    -o release-asset-resp.json -w "UPLOAD_HTTP=%{response_code}`n"
Get-Content release-asset-resp.json -Raw | ConvertFrom-Json |
    Select-Object name, size, state, browser_download_url | Format-List
