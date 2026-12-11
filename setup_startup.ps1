# Opens the latest Namitda newspaper (GitHub Pages) in the default browser at Windows login.
# Run on each PC (work, home):   powershell -ExecutionPolicy Bypass -File setup_startup.ps1
# Remove:                         powershell -ExecutionPolicy Bypass -File setup_startup.ps1 -Remove
param([switch]$Remove)

$url = "https://ckurusa.github.io/news-briefing/"
$startup = [Environment]::GetFolderPath("Startup")
$file = Join-Path $startup "namitda-paper.url"

if ($Remove) {
    if (Test-Path $file) { Remove-Item $file; Write-Host "Removed: $file" } else { Write-Host "Nothing to remove." }
    exit 0
}

Set-Content -Path $file -Value "[InternetShortcut]`r`nURL=$url" -Encoding ASCII
Write-Host "Created: $file"
Write-Host "The newspaper page opens in your default browser at each login."
