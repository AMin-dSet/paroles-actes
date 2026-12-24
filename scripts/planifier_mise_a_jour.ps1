# Register (or update) the Windows scheduled task for the automatic update:
# ingestion/mise_a_jour.py (press, executive, debates and votes when they have something
# new, then dbt and the website). It runs with the project's pythonw.exe (no window)
# when the user logs on (3 minutes later, for the network to come up), then every 12
# hours while the session stays open; only with a network connection, and a missed run
# starts as soon as possible.
# It replaces the former tasks, one per source, which are removed.
# Usage (PowerShell, from the repository root):
#   powershell -ExecutionPolicy Bypass -File scripts/planifier_mise_a_jour.ps1
# Remove: Unregister-ScheduledTask -TaskName "paroles-actes mise a jour"

$ErrorActionPreference = "Stop"
$nom = "paroles-actes mise a jour"
$anciennes = "paroles-actes collecte presse", "paroles-actes collecte DILA"
$root = Split-Path -Parent $PSScriptRoot
$pythonw = Join-Path $root ".venv\Scripts\pythonw.exe"
$script = Join-Path $root "ingestion\mise_a_jour.py"
if (-not (Test-Path $pythonw)) { throw "pythonw.exe introuvable : $pythonw (lancer make install)" }
if (-not (Test-Path $script)) { throw "script introuvable : $script" }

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
    -ExecutionTimeLimit (New-TimeSpan -Hours 2) -MultipleInstances IgnoreNew
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited

Register-ScheduledTask -TaskName $nom -Action $action -Trigger $trigger `
    -Settings $settings -Principal $principal `
    -Description "Met a jour les sources de paroles-actes, puis dbt et le site, a l'ouverture de session puis toutes les 12 h" `
    -Force | Out-Null
foreach ($a in $anciennes) {
    if (Get-ScheduledTask -TaskName $a -ErrorAction SilentlyContinue) {
        Unregister-ScheduledTask -TaskName $a -Confirm:$false
        "Ancienne tache retiree : $a"
    }
}
Get-ScheduledTask -TaskName "paroles-actes*" | Select-Object TaskName, State,
    @{n = 'Delai'; e = { $_.Triggers[0].Delay } }, @{n = 'Repetition'; e = { $_.Triggers[0].Repetition.Interval } }
