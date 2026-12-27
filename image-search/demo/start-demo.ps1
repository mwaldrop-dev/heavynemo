# Start the look-alike demo and open it when it is ready. Leave this window open. -Port runs a second page beside another one.
param([int]$Port = 8770)
Start-Job { param($p) for ($i = 0; $i -lt 120; $i++) { try { Invoke-WebRequest -UseBasicParsing "http://127.0.0.1:$p/start" -TimeoutSec 2 | Out-Null; Start-Process "http://127.0.0.1:$p"; break } catch { Start-Sleep 1 } } } -ArgumentList $Port | Out-Null
$here = '/mnt/' + $PSScriptRoot.Substring(0, 1).ToLower() + $PSScriptRoot.Substring(2).Replace('\', '/')
wsl.exe -d Ubuntu-24.04 -u root -- bash "$here/start-demo.sh" $Port
