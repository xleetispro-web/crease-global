# This companion uses only the signed laptop profile. The 15 minute trainer stays separate.
$ErrorActionPreference = 'Stop'
$base = [IO.Path]::GetDirectoryName($PSScriptRoot)
$root = Join-Path $base 'Training'
$exe = Join-Path $root 'runtime\pythonw.exe'
$runner = Join-Path $PSScriptRoot 'network_watch47.py'
$proof = Join-Path $PSScriptRoot 'PC-Workers47.proof.json'
if (!(Test-Path -LiteralPath $exe -PathType Leaf) -or (Test-Path -LiteralPath "$root\private\server35.flag")) {throw 'Laptop only'}
$settings47 = Get-Content -LiteralPath $proof -Raw | ConvertFrom-Json
if ((Get-FileHash -LiteralPath "$root\FILES.sha256").Hash -ne $settings47.details.target -or
    (Get-FileHash -LiteralPath $runner).Hash -ne $settings47.details.files.'network_watch47.py' -or
    (Get-FileHash -LiteralPath $PSCommandPath).Hash -ne $settings47.details.files.'Enable-WorkerWatch47.ps1') {throw 'Review the signed companion first'}
$name = 'Crease Global - Laptop worker supervisor'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$cmdline = '-B "' + $runner + '"'
$current = Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
if ($current) {
    if ($current.Actions.Execute -ne $exe -or $current.Actions.Arguments -ne $cmdline) {throw 'Task name in use'}
    return
}
$account = New-ScheduledTaskPrincipal -UserId $identity -LogonType Interactive -RunLevel Limited
$action = New-ScheduledTaskAction -Execute $exe -Argument $cmdline -WorkingDirectory $root
$timer = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(3) -RepetitionInterval (New-TimeSpan -Minutes 3)
$login = New-ScheduledTaskTrigger -AtLogOn -User $identity
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 45) -Priority 7 -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $name -Description 'Offline memory and signal processing under the existing Training Manager lock. No provider requests.' -Action $action -Settings $settings -Trigger @($login,$timer) -Principal $account | Out-Null
Start-ScheduledTask -TaskName $name
