# auto_push.ps1
# -----------------------------------------------------------------------------
# Scheduled maintenance + push for the Supply Chain Analytics project.
#
# Runs the monitoring snapshot (appends a dated KPI row), then commits and
# pushes ONLY if something actually changed. Commits are authored by the repo's
# configured git identity (the project owner) with no co-author trailer.
#
# Register this with Windows Task Scheduler (see scripts/register_task.ps1) or
# run it by hand:  powershell -File scripts/auto_push.ps1
# -----------------------------------------------------------------------------
$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo

# 1. Refresh the KPI snapshot / monitoring log.
python "$repo\python\maintenance_snapshot.py"

# 2. Stage changes and commit only if there is a diff.
git add -A
git diff --cached --quiet
if ($LASTEXITCODE -eq 0) {
    Write-Output "No changes to commit on $(Get-Date -Format yyyy-MM-dd)."
    exit 0
}

$today = Get-Date -Format "yyyy-MM-dd"
git commit -q -m "chore: weekly KPI monitoring snapshot ($today)"

# 3. Push to origin/main.
git push -q origin main
Write-Output "Pushed KPI snapshot for $today."
