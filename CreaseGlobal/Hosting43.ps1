# Run Check as the same standard identity used for the application. No automatic elevation.
[CmdletBinding(SupportsShouldProcess=$true,ConfirmImpact='High')]
param([ValidateSet('Check','Register','Restart','OpenHttps','ServerRole')][string]$Action='Check')
$ErrorActionPreference='Stop'
$WarningPreference='SilentlyContinue'
$ProgressPreference='SilentlyContinue'
$Root=(Get-Item -LiteralPath $PSScriptRoot).FullName
$Data=Join-Path $Root 'private'
$Py=Join-Path $Root 'runtime\python.exe'
$HostFile=Join-Path $Root 'service43.py'
$Binary='"'+$Py+'" -B "'+$HostFile+'" --service'
$Hash=[System.Security.Cryptography.SHA256]::Create()
try {$Id=([BitConverter]::ToString($Hash.ComputeHash([Text.Encoding]::UTF8.GetBytes($Root.ToLowerInvariant())))).Replace('-','').Substring(0,16).ToLowerInvariant()}
finally {$Hash.Dispose()}
$Name='CreaseGlobal43-'+$Id
$Scope=$Name+'-Internal'
$Windows=[Security.Principal.WindowsIdentity]::GetCurrent()
$Self=$Windows.User.Value
$IsAdmin=([Security.Principal.WindowsPrincipal]::new($Windows)).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
$Os=Get-CimInstance -ClassName Win32_OperatingSystem
$Server=([int]$Os.ProductType -eq 3 -and [int]$Os.BuildNumber -ge 26100)
function Get-CreaseService {
  return Get-CimInstance -ClassName Win32_Service -Filter "Name='$Name'"
}
function Get-CreaseSid([string]$Account) {
  if ($Account.StartsWith('.\')) {$Account=$env:COMPUTERNAME+$Account.Substring(1)}
  return ([Security.Principal.NTAccount]::new($Account)).Translate([Security.Principal.SecurityIdentifier]).Value
}
function Test-CreasePrivateAcl([string]$ServiceSid) {
  if (-not (Test-Path -LiteralPath $Data -PathType Container)) {return $false}
  $Acl=Get-Acl -LiteralPath $Data
  if (-not $Acl.AreAccessRulesProtected) {return $false}
  $Permit=$false
  foreach ($Entry in $Acl.Access) {
    if ($Entry.AccessControlType -ne 'Allow') {continue}
    $Sid=$Entry.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value
    if ($Sid -notin @($ServiceSid,'S-1-5-18','S-1-5-32-544','S-1-3-0')) {return $false}
    if ($Sid -eq $ServiceSid) {$Permit=$true}
  }
  return $Permit
}
$Service=Get-CreaseService
if ($Action -eq 'Check') {
  $Rdp=Get-ItemProperty -LiteralPath 'HKLM:\SYSTEM\CurrentControlSet\Control\Terminal Server\WinStations\RDP-Tcp'
  $RdpPolicy=Get-ItemProperty -LiteralPath 'HKLM:\SYSTEM\CurrentControlSet\Control\Terminal Server'
  $Profiles=@(Get-NetFirewallProfile)
  $Block=Get-NetFirewallRule -Name $Scope -ErrorAction SilentlyContinue
  $Protected=$false
  if ($Block -and $Block.Enabled -eq 'True' -and $Block.Action -eq 'Block' -and $Block.Direction -eq 'Inbound') {
    $Ports=$Block|Get-NetFirewallPortFilter
    $Program=$Block|Get-NetFirewallApplicationFilter
    $Protected=($Program.Program -eq $Py -and $Ports.Protocol -eq 'TCP' -and
      '8765' -in $Ports.LocalPort -and '8766' -in $Ports.LocalPort)
  }
  $Listening=@(Get-NetTCPConnection -State Listen | Where-Object {$_.LocalPort -in @(8443,8765,8766)})
  $Exposed=@($Listening|Where-Object {$_.LocalAddress -notin @('127.0.0.1','::1')})
  $PrivatePorts=($Exposed.Count -eq 0 -and 8443 -in $Listening.LocalPort -and 8765 -in $Listening.LocalPort -and 8766 -in $Listening.LocalPort)
  $Bound=($Service -and $Service.PathName -eq $Binary -and (Get-CreaseSid $Service.StartName) -eq $Self)
  $Reg=Get-ItemProperty -LiteralPath ("HKLM:\SYSTEM\CurrentControlSet\Services\"+$Name) -ErrorAction SilentlyContinue
  [pscustomobject]@{
    Server2025=$Server
    Nla=($RdpPolicy.fDenyTSConnections -eq 1 -or $Rdp.UserAuthentication -eq 1)
    Firewall=($Profiles.Count -ge 3 -and @($Profiles|Where-Object {$_.Enabled -ne 'True'}).Count -eq 0)
    PrivateAcl=(Test-CreasePrivateAcl $Self)
    InternalPorts=$PrivatePorts
    Service=($Bound -and $Service.State -eq 'Running')
    Recovery=($Bound -and $Reg.FailureActions.Length -gt 20 -and $Reg.FailureActionsOnNonCrashFailures -eq 1)
    LowPrivilege=(-not $IsAdmin -and $Self -notin @('S-1-5-18','S-1-5-19','S-1-5-20') -and $Windows.Groups.Value -notcontains 'S-1-5-32-544')
    Boot=($Bound -and $Service.StartMode -eq 'Auto')
    Guard=$Protected
  } | ConvertTo-Json -Compress
  exit 0
}
if (-not $Server) {throw 'Use the target Windows Server 2025 host. No changes made.'}
foreach ($Path in @($Root,$Py,$HostFile)) {
  if ((Get-Item -LiteralPath $Path -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {throw 'Use a local installation without reparse points.'}
}
if ($Action -eq 'ServerRole') {
  if ((Get-Item -LiteralPath $Data -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {throw 'Use an ordinary local private folder.'}
  if ($IsAdmin -or $Windows.Groups.Value -contains 'S-1-5-32-544') {throw 'Use the standard application identity.'}
  if (-not (Test-CreasePrivateAcl $Self)) {throw 'Check private directory ACLs first.'}
  if ($PSCmdlet.ShouldProcess($Data,'Disable heavy training on this server profile')) {
    $Flag=Join-Path $Data 'server35.flag'
    if (-not (Test-Path -LiteralPath $Flag)) {
      $File=[IO.File]::Open($Flag,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write)
      $File.Dispose()
    }
  }
  exit 0
}
if (-not $IsAdmin) {throw 'Open an elevated console for this specific administrator action only.'}
if ($Service -and $Service.PathName -ne $Binary) {throw 'Different service registration. Nothing changed.'}
if ($Action -eq 'Register') {
  if ($Service) {throw 'Already registered. Verify the existing installation before starting it.'}
  # The administrator should not need access to private data. The service checks its
  # own server role, Windows-protected identity and private files before starting the site.
  $Credential=Get-Credential -Message 'The existing dedicated non-administrator Windows identity that owns this installation'
  if (-not $Credential) {throw 'No credential supplied.'}
  $Sid=Get-CreaseSid $Credential.UserName
  if ($Sid -in @($Self,'S-1-5-18','S-1-5-19','S-1-5-20')) {throw 'Use the dedicated identity that controls the private directory.'}
  if ($PSCmdlet.ShouldProcess($Name,'Register only this service, enable automatic recovery, protect internal ports and start')) {
    if (-not (Get-NetFirewallRule -Name $Scope -ErrorAction SilentlyContinue)) {
      New-NetFirewallRule -Name $Scope -DisplayName $Scope -Program $Py -Protocol TCP -Direction Inbound -Action Block -LocalPort 8765,8766 -Profile Any | Out-Null
    }
    New-Service -Name $Name -BinaryPathName $Binary -Credential $Credential -StartupType Automatic -DisplayName ('Crease Global '+$Id) -Description 'Private supervisor and approved public proxy' | Out-Null
    $Sc=Join-Path $env:SystemRoot 'System32\sc.exe'
    & $Sc failure $Name reset= 86400 actions= restart/60000/restart/120000/restart/300000
    if ($LASTEXITCODE -ne 0) {throw 'Service registered. Verify recovery settings before starting.'}
    & $Sc failureflag $Name 1
    if ($LASTEXITCODE -ne 0) {throw 'Service registered. Verify non-crash recovery settings.'}
    Start-Service -Name $Name
  }
  exit 0
}
if (-not $Service) {throw 'Service has not been registered.'}
if ($Action -eq 'Restart') {
  if ($PSCmdlet.ShouldProcess($Name,'Restart only this Crease Global service')) {
    if ($Service.State -eq 'Running') {Restart-Service -Name $Name}
    else {Start-Service -Name $Name}
  }
  exit 0
}
if ($Action -eq 'OpenHttps') {
  $Ip=[Net.IPAddress]::Parse((Read-Host 'Dedicated local IPv4 address for this service only'))
  if ($Ip.AddressFamily -ne 'InterNetwork' -or [Net.IPAddress]::IsLoopback($Ip) -or -not (Get-NetIPAddress -IPAddress $Ip.IPAddressToString)) {throw 'Check dedicated address.'}
  $Endpoint=@(Get-NetTCPConnection -State Listen -LocalPort 443 -LocalAddress $Ip.IPAddressToString -ErrorAction SilentlyContinue)
  if ($Endpoint.Count -ne 1) {throw 'The dedicated Caddy listener must already be active.'}
  $Proxy=Get-CimInstance -ClassName Win32_Process -Filter ("ProcessId="+$Endpoint[0].OwningProcess)
  $Child=Get-CimInstance -ClassName Win32_Process -Filter ("ProcessId="+$Proxy.ParentProcessId)
  if ((Split-Path -Leaf $Proxy.ExecutablePath) -ne 'caddy.exe' -or $Child.ExecutablePath -ne $Py -or $Child.ParentProcessId -ne $Service.ProcessId) {throw 'This endpoint is not managed by this installation.'}
  $Rule=$Name+'-DedicatedHttps'
  if (Get-NetFirewallRule -Name $Rule -ErrorAction SilentlyContinue) {throw 'Existing rule retained. Verify scope manually.'}
  if ($PSCmdlet.ShouldProcess($Ip.IPAddressToString,'Permit HTTPS only for this Caddy program and dedicated local address')) {
    New-NetFirewallRule -Name $Rule -DisplayName $Rule -Direction Inbound -Action Allow -Program $Proxy.ExecutablePath -Protocol TCP -LocalPort 443 -LocalAddress $Ip.IPAddressToString -Profile Any | Out-Null
  }
}
