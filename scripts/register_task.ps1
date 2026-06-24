# register_task.ps1
# -----------------------------------------------------------------------------
# Registers (or re-registers) a Windows Scheduled Task that runs auto_push.ps1
# on a weekly cadence, so the project receives a periodic KPI-snapshot commit.
#
# Run once:   powershell -ExecutionPolicy Bypass -File scripts/register_task.ps1
# Remove:     Unregister-ScheduledTask -TaskName "SupplyChainAnalytics-AutoPush" -Confirm:$false
# Run now:    Start-ScheduledTask -TaskName "SupplyChainAnalytics-AutoPush"
# -----------------------------------------------------------------------------
$ErrorActionPreference = "Stop"

$taskName = "SupplyChainAnalytics-AutoPush"
$repo     = Split-Path -Parent $PSScriptRoot
$script   = Join-Path $repo "scripts\auto_push.ps1"

$action = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$script`"" `
    -WorkingDirectory $repo

# Weekly, Mondays at 10:00 AM. Adjust DaysOfWeek / At as desired.
$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday -At 10:00AM

$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable `
    -DontStopOnIdleEnd -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger `
    -Settings $settings -Description "Weekly KPI monitoring snapshot + push for the Supply Chain Analytics project." `
    -Force | Out-Null

Write-Output "Registered scheduled task '$taskName' (weekly, Mondays 10:00 AM)."
