# Stop only what start-live.ps1 started.
$here = '/mnt/' + $PSScriptRoot.Substring(0, 1).ToLower() + $PSScriptRoot.Substring(2).Replace('\', '/')
wsl.exe -d Ubuntu-24.04 -u root -- bash "$here/stop-live.sh"
