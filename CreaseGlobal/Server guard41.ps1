# Read-only by default. Optional rules cover only this exact Python and the internal port.
[CmdletBinding(SupportsShouldProcess=$true,ConfirmImpact='High')]
param([switch]$ProtectInternalListener)
$ErrorActionPreference='Stop'
$Exe=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot 'runtime\python.exe')).Path
$Rdp=Get-ItemProperty -LiteralPath 'HKLM:\SYSTEM\CurrentControlSet\Control\Terminal Server\WinStations\RDP-Tcp'
$RdpSwitch=Get-ItemProperty -LiteralPath 'HKLM:\SYSTEM\CurrentControlSet\Control\Terminal Server'
$System=Get-CimInstance Win32_OperatingSystem
$Listeners=@(Get-NetTCPConnection -State Listen | Where-Object { $_.LocalPort -in @(443,8765,8443,$Rdp.PortNumber) })
$AnyRemote=@($Listeners | Where-Object { $_.LocalPort -in @(8765,8443) -and $_.LocalAddress -notin @('127.0.0.1','::1') })
$Identity=[Security.Principal.WindowsIdentity]::GetCurrent()
$Elevated=([Security.Principal.WindowsPrincipal]::new($Identity)).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
$RuleName='CreaseGlobal-Internal-'+(Get-FileHash -LiteralPath $Exe).Hash.Substring(0,12)
if ($ProtectInternalListener) {
    if (-not $Elevated) {throw 'An elevated session is required only to add the scoped firewall rule.'}
    if (-not (Get-NetFirewallRule -Name $RuleName -ErrorAction SilentlyContinue)) {
        if ($PSCmdlet.ShouldProcess($Exe,'Block network ingress on TCP 8765 for this executable only')) {
            New-NetFirewallRule -Name $RuleName -DisplayName 'Crease Global internal service only' -Program $Exe -Direction Inbound -Action Block -Protocol TCP -LocalPort 8765 -Profile Any | Out-Null
        }
    }
}
$Profiles=@(Get-NetFirewallProfile | Where-Object { $_.Enabled -ne 'True' })
[pscustomobject]@{
    OperatingSystem=$System.Caption
    FreeRAMMiB=[Math]::Round($System.FreePhysicalMemory/1024)
    SecurityUpdates=(@(Get-HotFix -ErrorAction SilentlyContinue | Sort-Object InstalledOn -Descending | Select-Object -First 1).InstalledOn)
    ElevatedSession=$Elevated
    FirewallDisabledProfiles=$Profiles.Count
    ScopedRule=[bool](Get-NetFirewallRule -Name $RuleName -ErrorAction SilentlyContinue)
    RdpEnabled=($RdpSwitch.fDenyTSConnections -eq 0)
    NetworkLevelAuthentication=($Rdp.UserAuthentication -eq 1)
    ExistingHttpsListener=@($Listeners | Where-Object { $_.LocalPort -eq 443 }).Count
    ExposedInternalListeners=$AnyRemote.Count
    PrivateTlsConfigured=(Test-Path -LiteralPath (Join-Path $PSScriptRoot 'private\gateway.dpapi'))
    ServerMode=(Test-Path -LiteralPath (Join-Path $PSScriptRoot 'private\server35.flag'))
}
if ($AnyRemote.Count -or $Profiles.Count) { Write-Warning 'Resolve network restrictions before hosting.' }
if ($RdpSwitch.fDenyTSConnections -eq 0 -and $Rdp.UserAuthentication -ne 1) {Write-Warning 'Verify RDP Network Level Authentication before deployment.'}
Write-Output 'Review RDP source ranges, dedicated service identity, effective file ACLs and public proxy bindings separately. No RDP or shared HTTPS rules edited.'
