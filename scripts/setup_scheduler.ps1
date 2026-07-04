# =============================================================================
# MODULE 6 — Windows Task Scheduler setup for YouTube Ledger.  [SCAFFOLD]
# Registers a nightly task that runs the pipeline at 10:00 PM.
#
# Run ONCE from an elevated PowerShell in the project root:
#   powershell -ExecutionPolicy Bypass -File .\scripts\setup_scheduler.ps1
#
# Adjust $PythonExe to your venv's python if you use one.
# =============================================================================

$ProjectRoot = (Resolve-Path "$PSScriptRoot\..").Path
$PythonExe   = "python"                                  # or ".\.venv\Scripts\python.exe"
$Script      = Join-Path $ProjectRoot "scripts\run_pipeline.py"
$TaskName    = "YouTubeLedgerNightly"

$Action  = New-ScheduledTaskAction -Execute $PythonExe `
             -Argument "`"$Script`"" -WorkingDirectory $ProjectRoot
$Trigger = New-ScheduledTaskTrigger -Daily -At 10:00PM
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable `
             -DontStopOnIdleEnd -AllowStartIfOnBatteries

Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger `
    -Settings $Settings -Description "Nightly YouTube Ledger watch-time report" -Force

Write-Host "Registered scheduled task '$TaskName' (daily 10:00 PM)."
Write-Host "Test it now with:  Start-ScheduledTask -TaskName $TaskName"
