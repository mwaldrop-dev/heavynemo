# For Mike, once: opens the Claude command line's own sign-in in the browser, then shows its status. This script never sees the sign-in.
. "$PSScriptRoot\find-claude.ps1"; $c = Find-Claude
if (-not $c) { 'The Claude command line was not found.'; exit 1 }
& $c auth login
& $c auth status
