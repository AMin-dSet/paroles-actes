# Register (or update) the Windows scheduled task for the press collection.
# Runs ingestion/presse/collecte_quotidienne.py with the project's pythonw.exe
# (no window) when the user logs on (3 minutes later, for the network to come up),
# then every 12 hours while the session stays open; only with a network
# connection, and a missed run starts as soon as possible. The script itself skips
# a run within 6 hours of the last successful collection (several logons a day).
# Usage (PowerShell, from the repository root):
#   powershell -ExecutionPolicy Bypass -File scripts/planifier_collecte.ps1
# Remove: Unregister-ScheduledTask -TaskName "paroles-actes collecte presse"

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$pythonw = Join-Path $root ".venv\Scripts\pythonw.exe"
$script = Join-Path $root "ingestion\presse\collecte_quotidienne.py"
if (-not (Test-Path $pythonw)) { throw "pythonw.exe introuvable : $pythonw (lancer make install)" }

$action = New-ScheduledTaskAction -Execute $pythonw -Argument "`"$script`"" -WorkingDirectory $root
$user = "$env:USERDOMAIN\$env:USERNAME"
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
$trigger.Delay = "PT3M"
# A logon trigger takes its repetition from a one-time trigger (no -RepetitionInterval
# on -AtLogOn); no duration means "indefinitely".
$trigger.Repetition = (New-ScheduledTaskTrigger -Once -At (Get-Date) `
    -RepetitionInterval (New-TimeSpan -Hours 12)).Repetition
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -RunOnlyIfNetworkAvailable `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Hours 1) -MultipleInstances IgnoreNew
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited

Register-ScheduledTask -TaskName "paroles-actes collecte presse" -Action $action -Trigger $trigger `
    -Settings $settings -Principal $principal `
    -Description "Collecte des flux RSS (paroles-actes) a l'ouverture de session puis toutes les 12 h, puis dbt" `
    -Force | Out-Null
$task = Get-ScheduledTask -TaskName "paroles-actes collecte presse"
$task.Triggers | Select-Object @{n = 'Type'; e = { $_.CimClass.CimClassName } }, Delay,
    @{n = 'Repetition'; e = { $_.Repetition.Interval } }
