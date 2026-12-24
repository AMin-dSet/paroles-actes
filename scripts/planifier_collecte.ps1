# Register (or update) the Windows scheduled tasks for the automatic collections:
#   - press: ingestion/presse/collecte_quotidienne.py (RSS feeds, then dbt), skipped
#     within 6 hours of the last successful collection (several logons a day);
#   - DILA: ingestion/discours/collecte_dila.py (speeches of the executive, then dbt),
#     which stops at once when the DILA has published nothing new.
# Both run with the project's pythonw.exe (no window) when the user logs on (3 minutes
# later, for the network to come up), then every 12 hours while the session stays open;
# only with a network connection, and a missed run starts as soon as possible. They
# take turns on the warehouse: the time limit leaves room for the wait.
# Usage (PowerShell, from the repository root):
#   powershell -ExecutionPolicy Bypass -File scripts/planifier_collecte.ps1
# Remove: Unregister-ScheduledTask -TaskName "paroles-actes collecte presse"
#         Unregister-ScheduledTask -TaskName "paroles-actes collecte DILA"

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$pythonw = Join-Path $root ".venv\Scripts\pythonw.exe"
if (-not (Test-Path $pythonw)) { throw "pythonw.exe introuvable : $pythonw (lancer make install)" }

$taches = @(
    @{ Nom = "paroles-actes collecte presse"; Script = "ingestion\presse\collecte_quotidienne.py"
        Description = "Collecte des flux RSS (paroles-actes) a l'ouverture de session puis toutes les 12 h, puis dbt" },
    @{ Nom = "paroles-actes collecte DILA"; Script = "ingestion\discours\collecte_dila.py"
        Description = "Discours de l'executif, vie-publique.fr (paroles-actes) : a l'ouverture de session puis toutes les 12 h, si la DILA a publie, puis dbt" }
)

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

foreach ($t in $taches) {
    $script = Join-Path $root $t.Script
    if (-not (Test-Path $script)) { throw "script introuvable : $script" }
    $action = New-ScheduledTaskAction -Execute $pythonw -Argument "`"$script`"" -WorkingDirectory $root
    Register-ScheduledTask -TaskName $t.Nom -Action $action -Trigger $trigger `
        -Settings $settings -Principal $principal -Description $t.Description -Force | Out-Null
    $tache = Get-ScheduledTask -TaskName $t.Nom
    $tache.Triggers | Select-Object @{n = 'Tache'; e = { $t.Nom } },
        @{n = 'Type'; e = { $_.CimClass.CimClassName } }, Delay,
        @{n = 'Repetition'; e = { $_.Repetition.Interval } }
}
