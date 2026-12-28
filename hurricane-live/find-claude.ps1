# Find-Claude: path of the Claude Code command line, an installed one first, else the one that comes with the Claude desktop app.
# It must use its own sign-in, so settings that a Claude window passes to programs started from it are taken out of this window first.
function Find-Claude {
  foreach ($n in @(Get-ChildItem Env: | Where-Object { $_.Name -match '^(CLAUDE|ANTHROPIC)' } | ForEach-Object { $_.Name })) { [Environment]::SetEnvironmentVariable($n, $null, 'Process') }
  $c = Get-Command claude.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($c) { return $c.Source }
  $f = Get-ChildItem "$env:USERPROFILE\.local\bin\claude.exe", "$env:LOCALAPPDATA\Claude-Data\*\claude-code\*\*\claude.exe" -ErrorAction SilentlyContinue | Sort-Object LastWriteTime | Select-Object -Last 1
  if ($f) { return $f.FullName }
  return ''
}
