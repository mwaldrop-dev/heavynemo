# Starts the demo and opens it in the browser. Close this window or press Ctrl+C to stop it.
Start-Job {
  for ($i = 0; $i -lt 90; $i++) {
    try { Invoke-WebRequest http://localhost:8765/sql -UseBasicParsing -TimeoutSec 2 | Out-Null; Start-Process http://localhost:8765; break } catch { Start-Sleep 1 }
  }
} | Out-Null
wsl -d Ubuntu-24.04 -u root bash "/mnt/c/HeavyNemo Project/scripts/heavydb-cugeo/demo/start-demo.sh"
