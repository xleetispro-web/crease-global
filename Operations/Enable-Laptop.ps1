# Run in the signed-in laptop user's session. No administrator token or stored password.
$ErrorActionPreference = 'Stop'
$base = [IO.Path]::GetDirectoryName($PSScriptRoot)
$root = Join-Path $base 'Training'
$exe = Join-Path $root 'runtime\pythonw.exe'
$scriptFile = Join-Path $PSScriptRoot 'laptop_cycle.py'
if (!(Test-Path -LiteralPath $exe -PathType Leaf) -or !(Test-Path -LiteralPath $scriptFile -PathType Leaf) -or (Test-Path -LiteralPath "$root\private\server35.flag")) {throw 'Laptop installation required'}
if ((Get-FileHash -LiteralPath "$root\FILES.sha256").Hash -ne '88190cf3dca19008ef0b6c77d390c438b055fef103989879f7c42f04cf910064'){throw 'Review changes to the release first'}
$identity = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$name = 'Crease Global - PC training and relay'
$current = Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
if ($current -and ($current.Actions.Execute -ne $exe -or $current.Actions.Arguments -ne ('-B "' + $scriptFile + '"'))) {throw 'A different task already uses this name'}
$account = New-ScheduledTaskPrincipal -UserId $identity -LogonType Interactive -RunLevel Limited
$action = New-ScheduledTaskAction -Execute $exe -Argument ('-B "' + $scriptFile + '"') -WorkingDirectory $root
$timer = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(15) -RepetitionInterval (New-TimeSpan -Minutes 15)
$login = New-ScheduledTaskTrigger -AtLogOn -User $identity
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 45) -Priority 7 -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $name -Description 'Crease laptop-only offline training check and encrypted relay. Pause in Training Manager.' -Action $action -Settings $settings -Trigger @($login,$timer) -Principal $account -Force | Out-Null
Start-ScheduledTask -TaskName $name
