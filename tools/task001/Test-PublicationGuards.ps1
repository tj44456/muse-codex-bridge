$ErrorActionPreference='Stop'
$rows=@()
foreach($item in @(@('Inspect-Service-LandingPages.ps1','Assert-TestStart'),@('ReadOnly-Preflight.ps1','Read-DisplayObservation'))){
  $tokens=$null;$errors=$null
  $ast=[System.Management.Automation.Language.Parser]::ParseFile((Join-Path $PSScriptRoot $item[0]),[ref]$tokens,[ref]$errors)
  if($errors.Count){throw 'Revised script parse failed.'}
  $name=$item[1]
  $function=$ast.Find({param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq $name},$true)
  if(-not $function){throw 'Pure guard missing.'}
  . ([scriptblock]::Create($function.Extent.Text))
  $rows+=@{test=($item[0]+' revised parse');passed=$true}
}
$rejected=$false
try{Assert-TestStart 'https://example.com/'}catch{$rejected=$true}
if(-not $rejected){throw 'Non-start tab accepted.'}
$rows+=@{test='non-start address rejected by isolated pure guard';passed=$true}
Assert-TestStart 'ty:start'
$rows+=@{test='exact ty:start accepted by isolated pure guard';passed=$true}
$good=Get-Content -LiteralPath (Join-Path $PSScriptRoot 'evidence\preflight-final\display-current.txt') -Raw
$observed=Read-DisplayObservation $good
if(-not $observed.InspectionValid -or -not $observed.HdrEnabledOnEveryObservedPath){throw 'Saved actual HDR output did not parse.'}
$rows+=@{test='saved actual active HDR output parses';passed=$true}
foreach($case in @(
  @{name='missing target record rejected';text=($good -replace '(?m)^ Target:.*(?:\r?\n|$)','')},
  @{name='failed target query rejected even if process exit were zero';text=($good -replace 'advancedColorQuery=0','advancedColorQuery=5')},
  @{name='missing active output rejected';text=($good -replace '(?m)^ Output:.*(?:\r?\n|$)','')})){
  $rejected=$false
  try{$null=Read-DisplayObservation $case.text}catch{$rejected=$true}
  if(-not $rejected){throw ('Case accepted: '+$case.name)}
  $rows+=@{test=$case.name;passed=$true}
}
$disabled=$good -replace 'HDR_PQ2020=1','HDR_PQ2020=0' -replace 'colorSpace=12','colorSpace=0' -replace 'advancedEnabled=1','advancedEnabled=0'
$observed=Read-DisplayObservation $disabled
if(-not $observed.InspectionValid -or $observed.HdrEnabledOnEveryObservedPath){throw 'HDR-disabled state misclassified.'}
$rows+=@{test='valid HDR-disabled output inspected without claiming HDR';passed=$true}
[ordered]@{ObservedUtc=[DateTime]::UtcNow.ToString('o');Tests=$rows;Passed=$true;Scope='Isolated pure guard and parse tests. No UI actions or new hardware probe run.'}|ConvertTo-Json -Depth 6
