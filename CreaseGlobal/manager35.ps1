param([switch]$SelfTest,[ValidateSet('manager','file','folder','none')][string]$Picker='none')
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms,System.Drawing
[Windows.Forms.Application]::EnableVisualStyles()
$script:base=$PSScriptRoot
$script:work=$null
$script:due=[DateTime]::Now.AddSeconds(5)
function Invoke-Lab($op,$data=@{},[switch]$Async) {
    if($Async -and $script:work){$msg.Text='Manager busy. Pause or wait.';return}
    $pi=New-Object Diagnostics.ProcessStartInfo
    $pi.FileName=Join-Path $script:base 'runtime\python.exe'
    $pi.WorkingDirectory=$script:base
    $pi.Arguments="-B manager35.py $op"
    $pi.CreateNoWindow=$true
    $pi.UseShellExecute=$false
    $pi.RedirectStandardInput=$true
    $pi.RedirectStandardOutput=$true
    $pi.RedirectStandardError=$true
    $pi.EnvironmentVariables['CREASE_OFFLINE']='1'
    $p=[Diagnostics.Process]::Start($pi)
    $bytes=[Text.Encoding]::UTF8.GetBytes(($data | ConvertTo-Json -Compress))
    $p.StandardInput.BaseStream.Write($bytes,0,$bytes.Length)
    $p.StandardInput.Close()
    $stdout=$p.StandardOutput.ReadToEndAsync()
    $stderr=$p.StandardError.ReadToEndAsync()
    if($Async){
        $script:work=$p
        $script:reply=$stdout
        $msg.Text='Working. Leave the manager open.'
        return
    }
    $p.WaitForExit()
    $p.Dispose()
    return (($stdout.Result -split "\n" | Where-Object {$_ -match '^["{]' } | Select-Object -Last 1) | ConvertFrom-Json)
}
$form=New-Object Windows.Forms.Form
$form.Text='Crease Global   /   Training Manager'
$form.StartPosition='CenterScreen'
$form.ClientSize=New-Object Drawing.Size(932,675)
$form.AutoScroll=$true
$form.Font=New-Object Drawing.Font('Segoe UI',10)
$form.BackColor=[Drawing.Color]::FromArgb(242,246,249)
$form.ForeColor=[Drawing.Color]::FromArgb(25,48,70)
function New-Field($parent,$type,$text,$x,$y,$w,$h){
    $item=New-Object ('Windows.Forms.'+$type)
    $item.Text=$text
    $item.SetBounds($x,$y,$w,$h)
    $parent.Controls.Add($item)
    return $item
}
function Add-Action($parent,$caption,$x,$y,$width,$handler){
    $btn=New-Field $parent 'Button' $caption $x $y $width 36
    $btn.BackColor=[Drawing.Color]::FromArgb(15,92,98)
    $btn.ForeColor=[Drawing.Color]::White
    $btn.FlatStyle='Flat'
    $btn.Add_Click($handler)
}
function New-Section($caption){
    $page=New-Object Windows.Forms.TabPage
    $page.Text=$caption
    $page.BackColor=[Drawing.Color]::White
    $tabs.Controls.Add($page)
    return $page
}
function Confirm-Lab($prompt){
    return ([Windows.Forms.MessageBox]::Show($prompt,'Crease Global','YesNo','Warning') -eq 'Yes')
}
function Select-Folder($field){
    $dlg=New-Object Windows.Forms.FolderBrowserDialog
    if($dlg.ShowDialog() -eq 'OK'){$field.Text=$dlg.SelectedPath}
    $dlg.Dispose()
}
function Get-HistoryText { return (Invoke-Lab history).Replace([string][char]10,[Environment]::NewLine) }
$header=New-Field $form 'Label' 'CREASE     /     AI Training Manager' 20 14 600 40
$header.Font=New-Object Drawing.Font('Segoe UI Semibold',17)
$resources=New-Field $form 'Label' '' 22 61 880 30
$state=New-Field $form 'Label' '' 22 91 880 52
$tabs=New-Field $form 'TabControl' '' 16 145 900 450
$training=New-Section 'Training'
$dataset=New-Section 'Import dataset'
$remote=New-Section 'Pair and sync'
$recovery=New-Section 'Deployment and recovery'
$msg=New-Field $form 'Label' 'Local research only. No purchases or API calls.' 22 605 875 61
$mode=New-Field $training 'ComboBox' '' 14 15 268 35
$mode.DropDownStyle='DropDownList'
$mode.Items.AddRange(@('Full Historical Training','Incremental Training','Custom Dataset Training'))
$mode.SelectedIndex=1
Add-Action $training 'Start Training' 300 12 155 {Invoke-Lab train @{mode=$mode.Text} -Async}
Add-Action $training 'Pause safely' 465 12 150 {$auto.Checked=$false;$msg.Text=Invoke-Lab pause}
Add-Action $training 'Resume Training' 625 12 175 {Invoke-Lab resume @{} -Async}
$auto=New-Field $training 'CheckBox' 'Automatic Training mode' 14 60 315 32
Add-Action $training 'Sync Live Data' 330 58 165 {Invoke-Lab sync @{} -Async}
Add-Action $training 'Model history and accuracy' 505 58 265 {$metrics.Text=Get-HistoryText}
Add-Action $training 'Worker and league control room' 14 99 340 {Start-Process -FilePath 'http://127.0.0.1:8765/admin/training'}
$null=New-Field $training 'Label' 'Checks every 3 minutes. Pause waits for a checkpoint.' 370 102 490 28
$metrics=New-Field $training 'TextBox' '' 14 138 855 262
$metrics.Multiline=$true
$metrics.ReadOnly=$true
$metrics.WordWrap=$false
$metrics.ScrollBars='Both'
$metrics.Font=New-Object Drawing.Font('Consolas',10)
$metrics.Height=262
$null=New-Field $dataset 'Label' 'One complete dataset per file. All players and matches need stable positive numeric IDs.' 16 17 850 31
$file=New-Field $dataset 'TextBox' '' 16 57 830 35
Add-Action $dataset 'Select File' 16 101 141 {
    $dlg=New-Object Windows.Forms.OpenFileDialog
    $dlg.Filter='Training records|*.csv;*.json;*.txt;*.docx;*.pdf;*.zip'
    if($dlg.ShowDialog() -eq 'OK'){$file.Text=$dlg.FileName}
    $dlg.Dispose()
}
Add-Action $dataset 'Select Folder' 172 101 160 {Select-Folder $file}
$null=New-Field $dataset 'Label' "CSV or UTF-8 TXT header, JSON array keys, or plain DOCX paragraphs with CSV rows
match,date,format,gender,innings,attempt,batter,bowler,runs,wicket,legal
Example    91,2025-01-15,T20,female,1,1,101,202,2,0,1" 16 154 854 86
$null=New-Field $dataset 'Label' 'Permission reference' 16 253 177 27
$basis=New-Field $dataset 'TextBox' '' 202 251 540 32
$rights=New-Field $dataset 'CheckBox' 'I verified identities and permission for local retention, backups and research model training.' 16 290 850 48
Add-Action $dataset 'Import Dataset' 16 351 183 {
    if(!$rights.Checked){$msg.Text='Review storage and training permissions first.';return}
    if($script:work){$msg.Text='Wait for the active job first.';return}
    $params=@{path=$file.Text;basis=$basis.Text;rights=$rights.Checked}
    $preview=Invoke-Lab preview $params
    if($preview -notmatch 'Review ID ([a-f0-9]{64})$'){$msg.Text=$preview;return}
    $params.pin=$Matches[1]
    if([Windows.Forms.MessageBox]::Show($preview,'Import these records?','YesNo','Question') -eq 'Yes'){
        Invoke-Lab import $params -Async
    }
}
$null=New-Field $remote 'Label' 'Both computers need the same private synchronized folder and pairing key. Keep the key outside that folder.' 14 15 850 44
$role=New-Field $remote 'ComboBox' '' 14 62 170 32
$role.DropDownStyle='DropDownList'
$role.Items.AddRange(@('Laptop','Server'))
$role.SelectedIndex=0
$folder=New-Field $remote 'TextBox' '' 194 63 490 32
Add-Action $remote 'Select Folder' 695 59 156 {Select-Folder $folder}
$secret=New-Field $remote 'TextBox' '' 14 130 575 31
$secret.UseSystemPasswordChar=$true
Add-Action $remote 'Generate pairing key' 603 125 239 {
    $bytes=New-Object byte[] 32
    $rng=[Security.Cryptography.RandomNumberGenerator]::Create()
    $rng.GetBytes($bytes)
    $rng.Dispose()
    $secret.Text=[BitConverter]::ToString($bytes).Replace('-','')
}
$visible=New-Field $remote 'CheckBox' 'Temporarily reveal new key for secure pairing' 14 169 510 32
$visible.Add_CheckedChanged({$secret.UseSystemPasswordChar=!$visible.Checked})
$allowed=New-Field $remote 'CheckBox' 'I verified rights to transfer approved records and model artifacts privately between these machines.' 14 207 843 48
$null=New-Field $remote 'Label' 'Choose Server only on the inference PC. Restart the website after saving its role. Billing stays unchanged.' 14 265 843 52
Add-Action $remote 'Save pairing' 14 323 158 {
    if(!$allowed.Checked){$msg.Text='Confirm permitted inter-machine transfer first.';return}
    if(Confirm-Lab 'Save pairing under this Windows user and apply the selected role?'){
        Invoke-Lab pair @{role=$role.Text;folder=$folder.Text;key=$secret.Text;transfer=$true} -Async
        $secret.Clear()
        $visible.Checked=$false
    }
}
Add-Action $remote 'Send research to staging' 184 323 230 {Invoke-Lab stage @{} -Async}
$null=New-Field $recovery 'Label' 'Backup and Restore protect custom imports and candidate history. Keep existing full website backups separately.' 16 20 850 46
Add-Action $recovery 'Backup' 16 76 140 {Invoke-Lab backup @{} -Async}
Add-Action $recovery 'Restore' 170 76 140 {if(Confirm-Lab 'Restore newest verified custom lab backup? A recovery copy will be kept.'){Invoke-Lab restore @{} -Async}}
Add-Action $recovery 'Rollback' 324 76 158 {if(Confirm-Lab 'Return to the previous custom candidate or server staging package?'){Invoke-Lab rollback @{} -Async}}
$null=New-Field $recovery 'Label' 'Only exact champion files pinned by this application release can be deployed. New research stays in staging. Run first on the laptop, then on the paired server.' 16 149 845 74
Add-Action $recovery 'Deploy Best Verified Model' 16 232 255 {if(Confirm-Lab 'Transfer or verify only the current release-approved champion?'){Invoke-Lab deploy @{} -Async}}
Add-Action $recovery 'Open training guide' 288 232 217 {Start-Process -FilePath 'notepad.exe' -ArgumentList ('"'+(Join-Path $script:base 'MANAGER35.md')+'"')}
Add-Action $recovery 'Off-site backup' 525 232 228 {Start-Process -FilePath (Join-Path $script:base 'Offsite Backup.cmd') -WorkingDirectory $script:base}
$initial=Invoke-Lab status
$auto.Checked=$initial.automatic
if($initial.role -eq 'Server'){$role.SelectedIndex=1}
$auto.Add_CheckedChanged({$script:due=[DateTime]::Now.AddSeconds(5);$msg.Text=Invoke-Lab auto @{value=$auto.Checked}})
$metrics.Text=Get-HistoryText
$timer=New-Object Windows.Forms.Timer
$timer.Interval=5000
function Update-ManagerView {
    if($script:work -and $script:work.HasExited){
        $result=$script:reply.Result -split "\n" | Where-Object {$_ -match '^"'} | Select-Object -Last 1
        $msg.Text=if($result){$result | ConvertFrom-Json}else{'Interrupted. Check storage and resume.'}
        $script:work.Dispose()
        $script:work=$null
        $metrics.Text=Get-HistoryText
    }
    $info=Invoke-Lab status
    $state.Text=$info.role+'   |   Paired '+$info.paired+'   |   '+$info.state
    try{
        $cpu=(Get-CimInstance Win32_Processor | Measure-Object LoadPercentage -Average).Average
        $ram=Get-CimInstance Win32_OperatingSystem
        $disk=New-Object IO.DriveInfo([IO.Path]::GetPathRoot($script:base))
        $resources.Text=('System CPU {0}%     |     RAM available {1:N1} GB     |     SSD free {2:N1} GB' -f $cpu,($ram.FreePhysicalMemory/1MB),($disk.AvailableFreeSpace/1GB))
    }catch{$resources.Text='Resource counters unavailable. Disk checks remain active.'}
    if(!$SelfTest -and $auto.Checked -and !$script:work -and [DateTime]::Now -ge $script:due){
        $script:due=[DateTime]::Now.AddHours(1)
        Invoke-Lab cycle @{} -Async
    }
}
$timer.Add_Tick({Update-ManagerView})
$form.Add_FormClosing({param($sender,$eventArgs)
    if($script:work -and !$script:work.HasExited){
        $eventArgs.Cancel=$true
        $msg.Text='A job is active. Pause safely and wait for it to finish before closing.'
    }
})
Update-ManagerView
if($SelfTest){
    if($tabs.TabPages.Count -ne 4 -or !$metrics.Text -or !$initial.role){throw 'Manager failed'}
    Write-Output 'Four manager tabs, status, report and controls initialized.'
}else{
    if($Picker -ne 'none'){
        $tabs.SelectedTab=$dataset
        $form.Add_Shown({
            if($Picker -in 'file','folder'){
                $caption=if($Picker -eq 'file'){'Select File'}else{'Select Folder'}
                foreach($entry in $dataset.Controls){if($entry.Text -eq $caption){$entry.PerformClick();break}}
            }
        })
    }
    $timer.Start()
    $null=$form.ShowDialog()
}
$timer.Dispose()
$form.Dispose()
