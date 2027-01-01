$ErrorActionPreference = 'Stop'
$id = 'cjncgbdjhfbmcfcbbeijhbnbdkdecdli'
$dest = Join-Path $env:LOCALAPPDATA 'DescargadorYtdl'
if (-not (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'runtime\python\python.exe'))) { throw 'Extrae TODO el zip antes de instalar.' }
while (Get-Process chrome, msedge, opera, brave, vivaldi, chromium -ErrorAction SilentlyContinue) {
    if ((Read-Host 'Cierra por completo todos los navegadores (mira la bandeja junto al reloj) y pulsa Intro, o escribe S para seguir') -eq 's') { break }
}
try { Invoke-RestMethod 'http://127.0.0.1:8765/shutdown' -Method Post -Headers @{ 'X-Ytdl' = '1' } -Body '{}' | Out-Null; Start-Sleep 2 } catch {}
New-Item -ItemType Directory -Path $dest -Force | Out-Null
foreach ($f in 'runtime', 'servidor', 'extension') { Copy-Item -LiteralPath (Join-Path $PSScriptRoot $f) -Destination $dest -Recurse -Force }
Get-ChildItem $dest -Recurse -File | Unblock-File
$srv = Join-Path $dest 'servidor'
$cfg = Join-Path $srv 'config.json'
if (-not (Test-Path -LiteralPath $cfg)) {
    [IO.File]::WriteAllText($cfg, (@{ port = 8765; downloads = (Join-Path $env:USERPROFILE 'Downloads'); parallel = 2 } | ConvertTo-Json))
}
$bat = Join-Path $srv 'host.bat'
[IO.File]::WriteAllText($bat, "@echo off`r`n`"%~dp0..\runtime\python\python.exe`" -u `"%~dp0host.py`"`r`n")
$json = Join-Path $srv 'com.local.ytdl.json'
[IO.File]::WriteAllText($json, (@{ name = 'com.local.ytdl'; description = 'Servidor yt-dlp'; path = $bat; type = 'stdio'
    allowed_origins = @("chrome-extension://$id/") } | ConvertTo-Json))
foreach ($vendor in 'Google\Chrome', 'Chromium', 'Microsoft\Edge', 'BraveSoftware\Brave-Browser', 'Vivaldi', 'Opera Software') {
    $key = "HKCU:\Software\$vendor\NativeMessagingHosts\com.local.ytdl"
    New-Item -Path $key -Force | Out-Null
    Set-Item -Path $key -Value $json
}
# Restos de versiones anteriores
Unregister-ScheduledTask -TaskName 'Servidor yt-dlp' -Confirm:$false -ErrorAction SilentlyContinue
Remove-Item (Join-Path ([Environment]::GetFolderPath('Startup')) 'Servidor yt-dlp.lnk') -ErrorAction SilentlyContinue
Set-Clipboard -Value (Join-Path $dest 'extension')
Start-Process (Join-Path $PSScriptRoot 'GUIA.html')
Write-Host "`nInstalado. Sigue los pasos del navegador en la guia (la ruta ya esta copiada)." -ForegroundColor Green
