[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$OutputDirectory,[switch]$UseCurrentTyTabForTest)
# Narrow developer diagnostic: existing Ty process, six fixed public landing pages.
# No password fields/values, page bodies, account names or URLs with tokens saved.
# No play, sign-in, purchase, cookie, setting or system-control action is invoked.
$ErrorActionPreference='Stop'
if(-not $UseCurrentTyTabForTest){throw 'Explicit -UseCurrentTyTabForTest is required. Leave Ty unused and start from an unused ty:start tab.'}
function Assert-TestStart([string]$Address){
  if($Address -cne 'ty:start'){throw 'The current Ty tab must be exactly ty:start before testing. No navigation was performed.'}
}
if(Test-Path -LiteralPath $OutputDirectory){throw 'Use a fresh evidence directory.'}
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$pkg=@(Get-AppxPackage -Name Ty.HDR.UwpBrowser)
if($pkg.Count -ne 1 -or $pkg[0].Version.ToString() -ne '2.22.0.0'){throw 'Expected installed Ty 2.22.0.0.'}
$exe=Join-Path $pkg[0].InstallLocation 'TyUwpBrowser.exe'
if((Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash -ine '72f0acc56e3f8ea847ae562d50a8ac2d092fc17dbd1ffbcc58e3304af455b056'){throw 'Installed Ty source identity changed.'}
$app=@(Get-Process -Name TyUwpBrowser | Where-Object {$_.Path -eq $exe})
if($app.Count -ne 1){throw 'Expected one already running installed Ty.'}
$pidExpected=$app[0].Id
$born=$app[0].StartTime.ToUniversalTime().ToFileTimeUtc()
$pidCondition=[System.Windows.Automation.PropertyCondition]::new([System.Windows.Automation.AutomationElement]::ProcessIdProperty,[int]$pidExpected)
$appElement=[System.Windows.Automation.AutomationElement]::RootElement.FindFirst([System.Windows.Automation.TreeScope]::Descendants,$pidCondition)
if(-not $appElement){throw 'Exact Ty process has no accessible app root.'}
function Find-Control([string]$Name,[System.Windows.Automation.ControlType]$Type){
  $condition=[System.Windows.Automation.AndCondition]::new(
    [System.Windows.Automation.PropertyCondition]::new([System.Windows.Automation.AutomationElement]::NameProperty,$Name),
    [System.Windows.Automation.PropertyCondition]::new([System.Windows.Automation.AutomationElement]::ControlTypeProperty,$Type))
  $result=$appElement.FindAll([System.Windows.Automation.TreeScope]::Descendants,$condition)
  $visible=@($result | Where-Object {$_.Current.IsEnabled -and -not $_.Current.IsOffscreen})
  if($visible.Count -ne 1){throw ('Expected one visible app control: '+$Name)}
  return $visible[0]
}
function Navigate-Fixed([string]$Url){
  $current=Get-Process -Id $pidExpected
  if($current.Path -ne $exe -or $current.StartTime.ToUniversalTime().ToFileTimeUtc() -ne $born){throw 'Ty process identity changed.'}
  (Find-Control 'Address or search' ([System.Windows.Automation.ControlType]::Edit)).GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern).SetValue($Url)
  (Find-Control 'Go' ([System.Windows.Automation.ControlType]::Button)).GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke()
}
$initialAddress=(Find-Control 'Address or search' ([System.Windows.Automation.ControlType]::Edit)).GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern).Current.Value
Assert-TestStart $initialAddress
$targets=@(
  @{Service='Netflix';Url='https://www.netflix.com/'},
  @{Service='Prime Video';Url='https://www.primevideo.com/'},
  @{Service='Disney+';Url='https://www.disneyplus.com/'},
  @{Service='Hulu';Url='https://www.hulu.com/'},
  @{Service='Movies Anywhere';Url='https://moviesanywhere.com/welcome'},
  @{Service='Fandango at Home';Url='https://athome.fandango.com/'})
$allowed=@('Sign In','Sign in','SIGN IN','Log In','Log in','LOG IN','Login','SIGN UP','Sign Up','Sign up','Start Your Free Trial','Get Started','Continue','Retry','Try Again','Accept All','Reject All','Who''s watching?','Who is watching?','Profile selection','Access Denied','Access denied','Unsupported browser','Update your browser')
New-Item -ItemType Directory -Path $OutputDirectory | Out-Null
$rows=@();$started=[DateTime]::UtcNow
foreach($target in $targets){
  $row=[ordered]@{Service=$target.Service;RequestedOrigin=$target.Url;NavigationRequested=$false;ObservedUtc=$null;FinalOrigin=$null;UiElementCount=0;VisibleKnownMarkers=@();Playback='UNKNOWN - no intended entitled title played';Resolution=$null;StreamHdr='UNKNOWN';Failure=$null}
  try{
    Navigate-Fixed $target.Url;$row.NavigationRequested=$true
    Start-Sleep -Seconds 12
    $value=(Find-Control 'Address or search' ([System.Windows.Automation.ControlType]::Edit)).GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern).Current.Value
    $uri=$null
    if([uri]::TryCreate($value,[UriKind]::Absolute,[ref]$uri) -and $uri.Scheme -eq 'https'){$row.FinalOrigin=$uri.GetLeftPart([UriPartial]::Authority)}
    $all=$appElement.FindAll([System.Windows.Automation.TreeScope]::Descendants,[System.Windows.Automation.Condition]::TrueCondition)
    $row.UiElementCount=$all.Count
    foreach($element in $all){
      $info=$element.Current
      if(-not $info.IsPassword -and -not $info.IsOffscreen -and $info.Name -cin $allowed){$row.VisibleKnownMarkers+=,$info.Name}
    }
    $row.VisibleKnownMarkers=@($row.VisibleKnownMarkers | Sort-Object -Unique)
    $row.ObservedUtc=[DateTime]::UtcNow.ToString('o')
  }catch{$row.Failure=$_.Exception.Message}
  $rows+=,$row
  $row | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $OutputDirectory (($target.Service -replace '[^a-zA-Z]','')+'.json')) -Encoding UTF8
}
$restore=$null
try{Navigate-Fixed 'ty:start';$restore='Returned the explicitly approved initially unused ty:start tab to Ty start; browsing history was not erased.'}catch{$restore=$_.Exception.Message}
[ordered]@{StartedUtc=$started.ToString('o');FinishedUtc=[DateTime]::UtcNow.ToString('o');AppProcessId=$pidExpected;Version='2.22.0.0';SourceHash=(Get-FileHash -LiteralPath $PSCommandPath -Algorithm SHA256).Hash;Rows=$rows;FinalState=$restore;Scope='Public landing-page observation only, not proof of service playback, subscription, delivered resolution/HDR or physical output.'}|ConvertTo-Json -Depth 8|Set-Content -LiteralPath (Join-Path $OutputDirectory 'summary.json') -Encoding UTF8
Write-Output ('Six-service landing-page observations saved: '+$OutputDirectory)
