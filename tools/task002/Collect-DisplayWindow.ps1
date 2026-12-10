[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$OutputDirectory,[ValidateRange(1,12)][int]$Samples=10)
$ErrorActionPreference='Stop'
if(Test-Path -LiteralPath $OutputDirectory){throw 'Use a new directory; evidence will not be overwritten.'}
$probe=Join-Path $PSScriptRoot '..\task001\tools\display_probe.exe'
if((Get-FileHash -LiteralPath $probe -Algorithm SHA256).Hash -ine '152f24b23bb3ec682ab1e3dbc0565db8367da7bba23434cbd6ebf9e73d2391ba'){throw 'Read-only display probe hash changed.'}
New-Item -ItemType Directory -Path $OutputDirectory | Out-Null
$records=@()
for($i=0;$i -lt $Samples;$i++){
 $start=[DateTime]::UtcNow;$p=[Diagnostics.Process]::new();$p.StartInfo.FileName=$probe;$p.StartInfo.UseShellExecute=$false;$p.StartInfo.CreateNoWindow=$true;$p.StartInfo.RedirectStandardOutput=$true;$p.StartInfo.RedirectStandardError=$true
 try{
  if(-not $p.Start()){throw 'Probe could not start.'};$out=$p.StandardOutput.ReadToEndAsync();$err=$p.StandardError.ReadToEndAsync()
  if(-not $p.WaitForExit(3000)){$p.Kill();$p.WaitForExit();throw 'Only the task-owned display probe exceeded its bound and was stopped.'}
  $finish=[DateTime]::UtcNow;$name=('output-{0:00}.txt' -f $i);$out.Result|Set-Content -LiteralPath (Join-Path $OutputDirectory $name) -Encoding UTF8
  $records+=,[ordered]@{StartedUtc=$start.ToString('o');FinishedUtc=$finish.ToString('o');ExitCode=$p.ExitCode;Stdout=$name;Stderr=$err.Result;SHA256=(Get-FileHash -LiteralPath (Join-Path $OutputDirectory $name) -Algorithm SHA256).Hash}
 }finally{$p.Dispose()}
 if($i -lt $Samples-1){Start-Sleep -Milliseconds 1500}
}
$records|ConvertTo-Json -Depth 4|Set-Content -LiteralPath (Join-Path $OutputDirectory 'observations.json') -Encoding UTF8
Write-Output ('Read-only output samples recorded: '+$records.Count)
