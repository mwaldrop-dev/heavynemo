# Start the live hurricane demo and open it when the page answers. Leave this window open. -NoBrowser: don't open the page.
param([switch]$NoBrowser)
$url = 'http://127.0.0.1:8780'; $here = '/mnt/' + $PSScriptRoot.Substring(0, 1).ToLower() + $PSScriptRoot.Substring(2).Replace('\', '/')
try { if ((Invoke-RestMethod "$url/api/status" -TimeoutSec 3).app -eq 'hurricane-live') { "The demo is already running: $url"; if (-not $NoBrowser) { Start-Process $url }; exit 0 } } catch { }
foreach ($p in 8780, 8770, 6294, 8101, 55432) {
  if (Get-NetTCPConnection -State Listen -LocalPort $p -ErrorAction SilentlyContinue) {
    if ($p -in 8770, 6294) { "Not started: the satellite demo or another HeavyDB is running (port $p). Close it first with image-search\demo\stop-demo.ps1." } else { "Not started: another program uses port $p. Close it and try again." }
    exit 1
  }
}
. "$PSScriptRoot\find-claude.ps1"; $claude = Find-Claude                       # also takes away sign-in settings of any Claude window this was started from
# Keep Windows awake while this window is open; both GPU crashes here came while the laptop was in standby
Add-Type -Name Awake -Namespace Live -MemberDefinition '[System.Runtime.InteropServices.DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);'
[void][Live.Awake]::SetThreadExecutionState([uint32]2147483649)
if (-not $NoBrowser) { Start-Job { param($u) for ($i = 0; $i -lt 180; $i++) { try { Invoke-WebRequest -UseBasicParsing "$u/api/status" -TimeoutSec 2 | Out-Null; Start-Process $u; break } catch { Start-Sleep 1 } } } -ArgumentList $url | Out-Null }
wsl.exe -d Ubuntu-24.04 -u root -- bash "$here/live.sh" "$($claude.Replace('\', '/'))"
exit $LASTEXITCODE
