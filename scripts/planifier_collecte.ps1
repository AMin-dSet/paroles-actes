# Register (or update) the Windows scheduled task for the daily press collection.
# Runs ingestion/presse/collecte_quotidienne.py with the project's pythonw.exe
# (no window) at 07:00 and 19:00; a missed run starts as soon as possible.
# Usage (PowerShell, from the repository root):
#   powershell -ExecutionPolicy Bypass -File scripts/planifier_collecte.ps1
# Remove: Unregister-ScheduledTask -TaskName "paroles-actes collecte presse"

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$pythonw = Join-Path $root ".venv\Scripts\pythonw.exe"
$script = Join-Path $root "ingestion\presse\collecte_quotidienne.py"
if (-not (Test-Path $pythonw)) { throw "pythonw.exe introuvable : $pythonw (lancer make install)" }

$action = New-ScheduledTaskAction -Execute $pythonw -Argument "`"$script`"" -WorkingDirectory $root
$triggers = @(
    (New-ScheduledTaskTrigger -Daily -At "07:00"),
    (New-ScheduledTaskTrigger -Daily -At "19:00")
)
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 1) -MultipleInstances IgnoreNew

Register-ScheduledTask -TaskName "paroles-actes collecte presse" -Action $action -Trigger $triggers `
    -Settings $settings -Description "Collecte quotidienne des flux RSS (paroles-actes), puis dbt" -Force | Out-Null
Get-ScheduledTask -TaskName "paroles-actes collecte presse" | Get-ScheduledTaskInfo |
    Select-Object TaskName, NextRunTime
