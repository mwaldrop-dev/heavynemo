# Stop only what start-demo.ps1 started, with the same -Port.
param([int]$Port = 8770)
$here = '/mnt/' + $PSScriptRoot.Substring(0, 1).ToLower() + $PSScriptRoot.Substring(2).Replace('\', '/')
wsl.exe -d Ubuntu-24.04 -u root -- bash "$here/stop-demo.sh" $Port
