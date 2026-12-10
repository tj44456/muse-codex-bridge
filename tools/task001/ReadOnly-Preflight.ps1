[CmdletBinding()]
param([string]$OutputDirectory = (Join-Path $PSScriptRoot ('evidence\preflight-'+[DateTime]::UtcNow.ToString('yyyyMMddTHHmmssZ'))))
# Read-only package/hardware/display inspection. No app launch, network, renderer,
# display setter, settings change, credential access or installation.
$ErrorActionPreference='Stop'
function Read-DisplayObservation([string]$Text){
  $outputs=@([regex]::Matches($Text,'(?m)^ Output: ([^;]+); attached=1; resolution=(\d+)x(\d+); refresh=(\d+); bitsPerColor=(\d+); colorSpace=(\d+); HDR_PQ2020=([01]);'))
  $targets=@([regex]::Matches($Text,'(?m)^ Target: ([^;]+); outputTechnology=(\d+); advancedColorQuery=(-?\d+); advancedSupported=([01]); advancedEnabled=([01]); wideColorEnforced=([01]); bitsPerChannel=(\d+)'))
  $active=[regex]::Match($Text,'(?m)^Active display paths: (\d+)\s*$')
  if(-not $active.Success -or [int]$active.Groups[1].Value -lt 1 -or $outputs.Count -lt 1 -or $targets.Count -ne [int]$active.Groups[1].Value){throw 'Output inspection incomplete: missing active attached output or target records.'}
  $allHdr=$outputs.Count -eq $targets.Count
  foreach($output in $outputs){
    if([int]$output.Groups[2].Value -le 0 -or [int]$output.Groups[3].Value -le 0 -or [int]$output.Groups[4].Value -le 0 -or [int]$output.Groups[5].Value -le 0){throw 'Output inspection incomplete: invalid output dimensions, refresh or bit depth.'}
    if($output.Groups[7].Value -ne '1' -or $output.Groups[6].Value -ne '12'){$allHdr=$false}
  }
  foreach($target in $targets){
    if($target.Groups[3].Value -ne '0' -or [int]$target.Groups[7].Value -le 0){throw 'Output inspection incomplete: target Advanced Color query failed or bit depth missing.'}
    if($target.Groups[4].Value -ne '1' -or $target.Groups[5].Value -ne '1'){$allHdr=$false}
  }
  return [ordered]@{InspectionValid=$true;AttachedOutputCount=$outputs.Count;ActiveTargetCount=$targets.Count;HdrEnabledOnEveryObservedPath=[bool]$allHdr;Scope='Reported output mode only, not proof of HDR source delivery or calibrated physical output.'}
}
if(Test-Path -LiteralPath $OutputDirectory){throw 'Use a new evidence directory; originals will not be replaced.'}
$probe=Join-Path $PSScriptRoot 'tools\display_probe.exe'
$expectedProbe='152f24b23bb3ec682ab1e3dbc0565db8367da7bba23434cbd6ebf9e73d2391ba'
if((Get-FileHash -LiteralPath $probe -Algorithm SHA256).Hash -ine $expectedProbe){throw 'Read-only probe hash changed.'}
New-Item -ItemType Directory -Path $OutputDirectory | Out-Null
$started=[DateTime]::UtcNow
$alaska=[TimeZoneInfo]::ConvertTimeFromUtc($started,[TimeZoneInfo]::FindSystemTimeZoneById('Alaskan Standard Time'))
$result=[ordered]@{StartedUtc=$started.ToString('o');ClientDate=$alaska.ToString('yyyy-MM-dd HH:mm:ss')+' America/Anchorage';Package=$null;Cpu=@();MemoryBytes=$null;Os=$null;DisplayProbeExit=$null;DisplayProbeFailure=$null;DisplayObservation=$null;PayloadFiles=0;PayloadMatch=$null;Scope='Current output mode and installed bytes only. Service playback, HDCP, delivered HDR, calibration and subjective display quality are separate checks.'}
$pkg=@(Get-AppxPackage -Name Ty.HDR.UwpBrowser)
if($pkg.Count -ne 1){throw 'Expected one current-account Ty installation.'}
$pkg=$pkg[0]
if($pkg.Version.ToString() -ne '2.22.0.0'){throw 'This reviewed receipt is for Ty 2.22.0.0; inspect a changed build before updating its pins.'}
$result.Package=[ordered]@{Version=$pkg.Version.ToString();Status=$pkg.Status.ToString();ExeSHA256=(Get-FileHash -LiteralPath (Join-Path $pkg.InstallLocation 'TyUwpBrowser.exe') -Algorithm SHA256).Hash}
$result.Cpu=@(Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors)
$result.MemoryBytes=(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory
$result.Os=Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version,BuildNumber
$receiptPath=Join-Path $pkg.InstallLocation 'build-receipt.json'
$receiptHash=(Get-FileHash -LiteralPath $receiptPath -Algorithm SHA256).Hash
if($receiptHash -ine '1dda6634d9c87b6d0e73d40ce830a321e3c082f6c152ded8996bab96e7f081af'){throw 'Installed build receipt differs from the reviewed 2.22 receipt.'}
$receipt=Get-Content -LiteralPath $receiptPath -Raw | ConvertFrom-Json
$payload=@();$match=$true
foreach($entry in $receipt.Payload){
  $root=[IO.Path]::GetFullPath($pkg.InstallLocation).TrimEnd('\')+'\'
  $path=[IO.Path]::GetFullPath((Join-Path $root $entry.Path))
  if(-not $path.StartsWith($root,[StringComparison]::OrdinalIgnoreCase)){throw 'Receipt path outside installed package.'}
  $actual=(Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash
  $okay=$actual -ieq $entry.SHA256
  if(-not $okay){$match=$false}
  $payload+=,[ordered]@{Path=$entry.Path;SHA256=$actual;MatchesReceipt=$okay}
}
$payload+=,[ordered]@{Path='build-receipt.json';SHA256=$receiptHash;MatchesReceipt=$true}
$installedCount=@(Get-ChildItem -LiteralPath $pkg.InstallLocation -Recurse -File).Count
if($installedCount -ne $payload.Count){$match=$false}
$result.PayloadFiles=$payload.Count;$result.PayloadMatch=$match
$payload | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $OutputDirectory 'payload.json') -Encoding UTF8
$process=[Diagnostics.Process]::new()
$process.StartInfo.FileName=$probe
$process.StartInfo.UseShellExecute=$false;$process.StartInfo.CreateNoWindow=$true
$process.StartInfo.RedirectStandardOutput=$true;$process.StartInfo.RedirectStandardError=$true
try{
  if(-not $process.Start()){throw 'Probe did not start.'}
  $stdout=$process.StandardOutput.ReadToEndAsync();$stderr=$process.StandardError.ReadToEndAsync()
  if(-not $process.WaitForExit(30000)){$process.Kill();$process.WaitForExit();throw 'Only the diagnostic probe exceeded its 30-second bound and was stopped.'}
  $result.DisplayProbeExit=$process.ExitCode
  $stdout.Result | Set-Content -LiteralPath (Join-Path $OutputDirectory 'display-current.txt') -Encoding UTF8
  $stderr.Result | Set-Content -LiteralPath (Join-Path $OutputDirectory 'display-stderr.txt') -Encoding UTF8
  $result.DisplayObservation=Read-DisplayObservation $stdout.Result
}catch{$result.DisplayProbeFailure=$_.Exception.Message}finally{$process.Dispose()}
$result.FinishedUtc=[DateTime]::UtcNow.ToString('o')
$result|ConvertTo-Json -Depth 8|Set-Content -LiteralPath (Join-Path $OutputDirectory 'summary.json') -Encoding UTF8
Write-Output ('Read-only evidence saved: '+$OutputDirectory)
if($result.DisplayProbeFailure -or $result.DisplayProbeExit -ne 0 -or -not $match){throw 'Preflight incomplete or failed; see the preserved evidence.'}
