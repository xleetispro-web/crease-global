param([switch]$SelfTest)
# Desktop UI, no network listener. Only the signed runtime handles saved credentials.
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms,System.Drawing
$base=Split-Path -Parent $PSScriptRoot
$dir=Join-Path $base 'Training'
$expected='c228bf6ee6b5ff80724dd9f374f701a3ddb4ab098cb593c9b4a993577d542f7e'
if((Get-FileHash -LiteralPath "$dir\FILES.sha256").Hash -ne $expected -or (Test-Path -LiteralPath "$dir\private\server35.flag")){throw 'Check laptop version and role.'}
function Invoke-ConnectorRequest($payload) {
    $info=New-Object Diagnostics.ProcessStartInfo
    $info.FileName=Join-Path $dir 'runtime\python.exe'
    $info.Arguments='-B -c "import bootstrap;bootstrap.verify_app();import manager35,json,sys;print(json.dumps(manager35.main(''connector50'',json.loads(sys.stdin.buffer.read()))))"'
    $info.WorkingDirectory=$dir
    $info.CreateNoWindow=$true
    $info.UseShellExecute=$false
    $info.RedirectStandardInput=$true
    $info.RedirectStandardOutput=$true
    $info.RedirectStandardError=$true
    $info.EnvironmentVariables['CREASE_OFFLINE']='1'
    $info.EnvironmentVariables['CREASE_DATA']=Join-Path $dir 'private'
    $proc=[Diagnostics.Process]::Start($info)
    try{
        $bytes=[Text.Encoding]::UTF8.GetBytes(($payload|ConvertTo-Json -Compress))
        $proc.StandardInput.BaseStream.Write($bytes,0,$bytes.Length)
        $proc.StandardInput.Close()
        $reply=$proc.StandardOutput.ReadToEndAsync()
        $errors=$proc.StandardError.ReadToEndAsync()
        $proc.WaitForExit()
        if($proc.ExitCode){throw 'Connector unavailable. Check key, version, empty new folder and active worker.'}
        return ($reply.Result | ConvertFrom-Json)
    } finally {$proc.Dispose()}
}
[Windows.Forms.Application]::EnableVisualStyles()
$win=New-Object Windows.Forms.Form
$win.Text='Crease Global  /  Connector'
$win.Font=New-Object Drawing.Font('Segoe UI',10)
$win.ClientSize=New-Object Drawing.Size(690,555)
$win.AutoScroll=$true
$win.BackColor=[Drawing.Color]::White
function New-ConnectorField($kind,$caption,$x,$y,$width,$height){
    $item=New-Object "Windows.Forms.$kind"
    $item.Text=$caption
    $item.SetBounds($x,$y,$width,$height)
    $win.Controls.Add($item)
    return $item
}
function Add-ConnectorButton($caption,$x,$y,$w,$run){
    $b=New-ConnectorField Button $caption $x $y $w 36
    $b.Tag=$run
    $b.Add_Click({try{& $this.Tag}catch{$msg.Text='Check key, matching versions, folder and worker. New connectors require an empty folder.'}})
}
function Update-ConnectorView {
    $s=Invoke-ConnectorRequest @{action='list'}
    $list.Items.Clear()
    foreach($item in $s.names){$null=$list.Items.Add($item)}
    $list.Text=if($s.active){$s.active}else{'primary'}
    $current.Text=if($s.active){"Laptop  /  Active server    "+$s.active}else{'Laptop  /  No server saved'}
    $pace.SelectedItem=$s.mode
}
$current=New-ConnectorField Label '' 22 18 630 32
$current.Font=New-Object Drawing.Font('Segoe UI Semibold',14)
$null=New-ConnectorField Label 'Choose a saved connector or type a new name (a-z, 0-9, _ or -). One active server at a time.' 22 57 646 44
$list=New-ConnectorField ComboBox '' 22 102 290 32
Add-ConnectorButton 'Use saved' 320 99 146 {
    if(!$allow.Checked){$msg.Text='Confirm permitted transfers for the selected server.';return}
    $msg.Text=Invoke-ConnectorRequest @{action='use';label=$list.Text;transfer=$true}
    Update-ConnectorView
}
Add-ConnectorButton 'Check connection' 477 99 183 {$msg.Text=Invoke-ConnectorRequest @{action='check'}}
$null=New-ConnectorField Label 'New connector only. Enter your existing unsaved key or generate one for a new server.' 22 154 640 43
$secret=New-ConnectorField TextBox '' 22 201 445 31
$secret.UseSystemPasswordChar=$true
$show=New-ConnectorField CheckBox 'Show new key here only. Enter it in the private server Home > Add connector before saving.' 22 246 640 48
$show.Add_CheckedChanged({$secret.UseSystemPasswordChar=!$show.Checked})
Add-ConnectorButton 'Generate new key' 477 196 183 {
    if($secret.Text -or $list.Items.Contains($list.Text)){$msg.Text='Choose a new name and an empty key field. Saved keys cannot be replaced.';return}
    $bytes=New-Object byte[] 32
    $rng=[Security.Cryptography.RandomNumberGenerator]::Create()
    try{$rng.GetBytes($bytes);$secret.Text=[BitConverter]::ToString($bytes).Replace('-','')}finally{$rng.Dispose()}
}
$allow=New-ConnectorField CheckBox 'I authorize private transfer for this server within existing source permissions.' 22 294 640 36
Add-ConnectorButton 'Save new connector' 22 336 210 {
    if(!$allow.Checked -or $secret.Text -notmatch '^[a-fA-F0-9]{64}$' -or $list.Text -cnotmatch '^[a-z0-9][a-z0-9_-]{0,23}$'){$msg.Text='Check the name, full 64-character key and permission.';return}
    $msg.Text=Invoke-ConnectorRequest @{action='add';label=$list.Text;key=$secret.Text;transfer=$true}
    if($msg.Text.StartsWith('Laptop saved')){$secret.Clear();$show.Checked=$false;Update-ConnectorView}
}
$null=New-ConnectorField Label 'Sync only the dedicated Exchange folders. A saved key alone does not move files.' 245 334 423 59
$null=New-ConnectorField Label 'Laptop performance' 22 404 183 34
$pace=New-ConnectorField ComboBox '' 215 402 166 34
$pace.DropDownStyle='DropDownList'
$pace.Items.AddRange(@('High','Balanced'))
Add-ConnectorButton 'Save performance' 397 398 203 {$msg.Text=Invoke-ConnectorRequest @{action='pace';mode=$pace.Text}}
$msg=New-ConnectorField Label 'High allows three checkpoints per cycle. Balanced allows one. Both preserve resource limits.' 22 461 640 88
Update-ConnectorView
if($SelfTest){'Connector read-only startup OK'}else{$null=$win.ShowDialog()}
$win.Dispose()
