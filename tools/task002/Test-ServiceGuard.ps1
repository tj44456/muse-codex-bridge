$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'ServiceGuard.ps1')
$cases=@(
 @('Hulu','https://www.hulu.com/watch/fixture',$true),
 @('Hulu','https://example.com/',$false),
 @('Hulu','https://www.hulu.com.attacker.invalid/',$false),
 @('Hulu','https://www.hulu.com@attacker.invalid/',$false),
 @('Hulu','https://attacker@www.hulu.com/',$false),
 @('Hulu','http://www.hulu.com/',$false),
 @('Hulu','https://www.hulu.com:444/',$false),
 @('Hulu','not an address',$false),
 @('Netflix','https://www.netflix.com/watch/fixture',$true),
 @('Prime','https://www.primevideo.com/',$true),
 @('Unknown','https://www.hulu.com/',$false)
)
foreach($c in $cases){if((Test-ServiceAddress $c[0] $c[1]) -ne $c[2]){throw 'Address guard case failed.'}}
if(-not (Test-ServiceReport 'Hulu' "Site origin: https://www.hulu.com`r`n")){throw 'Valid origin rejected.'}
if(Test-ServiceReport 'Hulu' "Site origin: https://www.netflix.com`n"){throw 'Wrong service accepted.'}
if(Test-ServiceReport 'Hulu' 'No origin recorded'){throw 'Missing origin accepted.'}
if(Test-ServiceReport 'Hulu' "Site origin: https://www.hulu.com`nSite origin: https://www.hulu.com`n"){throw 'Ambiguous origins accepted.'}
[ordered]@{Checks=15;Passed=15;NetworkCalls=0;UiActions=0;Scope='Pure service/address and report-origin checks; live capture remains separately observed.'}|ConvertTo-Json
