# Run on the authorized Windows publisher host only after all deltas have been sealed.
param([Parameter(Mandatory)][string]$OutputDirectory)
$ErrorActionPreference='Stop'
$d=(Resolve-Path -LiteralPath $OutputDirectory).Path
$a=Get-Content -LiteralPath "$d\proof.json" -Raw|ConvertFrom-Json
$b=Get-Content -LiteralPath "$d\direct\proof.json" -Raw|ConvertFrom-Json
$c=Get-Content -LiteralPath "$d\prior\proof.json" -Raw|ConvertFrom-Json
if($c.tree -ne $a.tree -or $c.target -ne $a.target -or $a.tree -ne $b.tree -or $a.target -ne $b.target -or $a.target -notmatch '^[0-9a-f]{64}$'){throw 'Release manifests disagree'}
[System.IO.File]::WriteAllText("$d\target.txt",$a.target,[Text.Encoding]::ASCII)
$exe="$d\CreaseGlobal-Repair-20.29.exe"
if(Test-Path -LiteralPath $exe){throw 'Use a clean output path'}
& "$env:windir\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe /platform:x64 /optimize+ /reference:System.ServiceProcess.dll /reference:System.Windows.Forms.dll /reference:System.Drawing.dll "/resource:$d\CreaseGlobal-update.zip,recent" "/resource:$d\direct\CreaseGlobal-update.zip,direct" "/resource:$d\prior\CreaseGlobal-update.zip,prior" "/resource:$d\target.txt,target" "/resource:$PSScriptRoot\Apply.py,apply" "/out:$exe" "$PSScriptRoot\Repair.cs"
if($LASTEXITCODE -ne 0){throw 'Build failed'}
Get-FileHash -LiteralPath $exe -Algorithm SHA256
