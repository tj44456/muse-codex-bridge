[CmdletBinding()]
param([Parameter(Mandatory=$true)][ValidateSet('Netflix','Prime','Disney','Hulu','MoviesAnywhere','Fandango')][string]$Service,[Parameter(Mandatory=$true)][string]$PrivateEvidenceDirectory)
# Only the owner's already-selected tab. No navigation, sign-in or Play action.
# Refuse before invoking diagnostics when its service cannot be established.
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'ServiceGuard.ps1')
if(Test-Path -LiteralPath $PrivateEvidenceDirectory){throw 'Existing evidence refused.'}
$legacy='F:\logic-theorist\TyUwpBrowser\tests\Test-StreamingDiagnosticsUi.ps1'
if((Get-FileHash -LiteralPath $legacy -Algorithm SHA256).Hash -ine '3a4c25ae4942f349db92d394a23de82069d8fcb9dd1462f89c2980e35bd88e61'){throw 'Existing native diagnostic harness changed; inspect before using.'}
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$pkg=@(Get-AppxPackage -Name Ty.HDR.UwpBrowser)
if($pkg.Count -ne 1 -or $pkg[0].Version.ToString() -ne '2.22.0.0'){throw 'Expected reviewed installed Ty 2.22.'}
$exe=Join-Path $pkg[0].InstallLocation 'TyUwpBrowser.exe'
if((Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash -ine '72f0acc56e3f8ea847ae562d50a8ac2d092fc17dbd1ffbcc58e3304af455b056'){throw 'Installed Ty changed.'}
$p=@(Get-Process -Name TyUwpBrowser -ErrorAction SilentlyContinue|Where-Object{$_.Path -eq $exe})
if($p.Count -ne 1){throw 'Expected one exact installed Ty process.'}
$pidCondition=[System.Windows.Automation.PropertyCondition]::new([System.Windows.Automation.AutomationElement]::ProcessIdProperty,[int]$p[0].Id)
$app=[System.Windows.Automation.AutomationElement]::RootElement.FindFirst([System.Windows.Automation.TreeScope]::Descendants,$pidCondition)
if(-not $app){throw 'Ty window unavailable; no diagnostic invoked.'}
$c=[System.Windows.Automation.AndCondition]::new([System.Windows.Automation.PropertyCondition]::new([System.Windows.Automation.AutomationElement]::NameProperty,'Address or search'),[System.Windows.Automation.PropertyCondition]::new([System.Windows.Automation.AutomationElement]::ControlTypeProperty,[System.Windows.Automation.ControlType]::Edit))
$controls=@($app.FindAll([System.Windows.Automation.TreeScope]::Descendants,$c)|Where-Object{-not $_.Current.IsOffscreen -and $_.Current.IsEnabled})
if($controls.Count -ne 1){throw 'One visible Ty address control required; no diagnostic invoked.'}
$address=$controls[0].GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern).Current.Value
if(-not (Test-ServiceAddress $Service $address)){throw 'Selected tab does not match the requested service; no diagnostic invoked.'}
$before=[DateTime]::UtcNow.ToString('o')
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $legacy -Only Playback -OutputDirectory $PrivateEvidenceDirectory
$code=$LASTEXITCODE
$accepted=$false
$reports=@(Get-ChildItem -LiteralPath $PrivateEvidenceDirectory -Filter 'playback-check-*.txt' -File -ErrorAction SilentlyContinue)
if($code -eq 0 -and $reports.Count -eq 1){$accepted=Test-ServiceReport $Service ([IO.File]::ReadAllText($reports[0].FullName))}
$r=[ordered]@{ExpectedService=$Service;PrecheckMatched=$true;RequestedUtc=$before;HarnessExitCode=$code;ReportCount=$reports.Count;ReportServiceMatched=$accepted;MayPublishAfterPrivacyReview=$accepted;MovieVersusAdvertisement='Owner confirmation still required';Scope='Service identity guard, not entitlement or playback certification.'}
if(Test-Path -LiteralPath $PrivateEvidenceDirectory){$r|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $PrivateEvidenceDirectory 'service-guard.json') -Encoding UTF8}
if(-not $accepted){throw 'Diagnostic failed or service changed; keep raw output private and do not count it as this service.'}
$r|ConvertTo-Json
