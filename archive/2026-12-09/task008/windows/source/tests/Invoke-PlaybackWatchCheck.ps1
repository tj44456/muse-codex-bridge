[CmdletBinding()]
param(
    [string]$PackageName = 'Ty.HDR.UwpBrowser',
    [ValidateRange(30, 300)][int]$TimeoutSeconds = 180,
    [string]$OutputDirectory = ''
)

# External test harness. Activates the installed app's owned-fixture check only;
# it never inspects browser page text, cookies, accounts or other applications.
$ErrorActionPreference = 'Stop'
if ([string]::IsNullOrWhiteSpace($OutputDirectory)) { $OutputDirectory = Join-Path (Join-Path $PSScriptRoot 'playback-watch-results') ([datetime]::UtcNow.ToString('yyyyMMddTHHmmssfffZ')+'-'+[guid]::NewGuid().ToString('N')) }
if ((Test-Path -LiteralPath (Join-Path $OutputDirectory 'activation.json')) -or (Test-Path -LiteralPath (Join-Path $OutputDirectory 'playback-watch-check.json'))) { throw 'Keep the existing evidence and choose a new output directory.' }
if (-not ('TyPlaybackWatchTests.Activator' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
namespace TyPlaybackWatchTests {
    [ComImport, Guid("2E941141-7F97-4756-BA1D-9DECDE894A3D"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IApplicationActivationManager {
        [PreserveSig] int ActivateApplication([MarshalAs(UnmanagedType.LPWStr)] string appId,
            [MarshalAs(UnmanagedType.LPWStr)] string arguments, uint options, out uint processId);
        [PreserveSig] int ActivateForFile([MarshalAs(UnmanagedType.LPWStr)] string appId, IntPtr items,
            [MarshalAs(UnmanagedType.LPWStr)] string verb, out uint processId);
        [PreserveSig] int ActivateForProtocol([MarshalAs(UnmanagedType.LPWStr)] string appId, IntPtr items, out uint processId);
    }
    [ComImport, Guid("45BA127D-10A8-46EA-8AB7-56EA9078943C")]
    class ApplicationActivationManager {}
    public static class Activator {
        public static uint Activate(string appId) {
            var instance = new ApplicationActivationManager();
            try {
                uint processId;
                Marshal.ThrowExceptionForHR(((IApplicationActivationManager)instance)
                    .ActivateApplication(appId, "--playback-watch-check", 0, out processId));
                return processId;
            } finally { Marshal.FinalReleaseComObject(instance); }
        }
    }
}
'@
}

$packages = @(Get-AppxPackage -Name $PackageName | Where-Object { -not $_.IsFramework })
if ($packages.Count -ne 1) { throw "Expected one installed package named $PackageName." }
$package = $packages[0]
$executable = [IO.Path]::GetFullPath((Join-Path $package.InstallLocation 'TyUwpBrowser.exe'))
$reportPath = Join-Path $env:LOCALAPPDATA ('Packages\' + $package.PackageFamilyName + '\LocalState\playback-watch-check.json')
$priorWrite = [DateTime]::MinValue
if (Test-Path -LiteralPath $reportPath) { $priorWrite = (Get-Item -LiteralPath $reportPath).LastWriteTimeUtc }
New-Item -ItemType Directory -Path $OutputDirectory -Force | Out-Null
$started = [DateTime]::UtcNow
$appProcessId = [TyPlaybackWatchTests.Activator]::Activate($package.PackageFamilyName + '!App')
$process = Get-Process -Id $appProcessId
if (-not [string]::Equals($process.Path, $executable, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Activated process does not match the installed executable.'
}
$processStart = $process.StartTime.ToUniversalTime()
$fresh = $false
$report = $null
$deadline = $started.AddSeconds($TimeoutSeconds)
do {
    if (Test-Path -LiteralPath $reportPath) {
        $fresh = (Get-Item -LiteralPath $reportPath).LastWriteTimeUtc -gt $priorWrite
        if ($fresh) {
            # The app writes asynchronously. A newly created but incomplete file
            # is not a completed report; retry parsing inside the same deadline.
            try { $report = Get-Content -LiteralPath $reportPath -Raw | ConvertFrom-Json }
            catch { $report = $null }
            if ($null -ne $report -and $null -ne $report.passed -and $null -ne $report.checks) { break }
        }
    }
    Start-Sleep -Milliseconds 250
} while ([DateTime]::UtcNow -lt $deadline)

$valid = $null -ne $report -and $null -ne $report.passed -and $null -ne $report.checks
if ($valid) {
    Copy-Item -LiteralPath $reportPath -Destination (Join-Path $OutputDirectory 'playback-watch-check.json') -Force
}
$checks = @()
if ($valid) { $checks = @($report.checks) }
$passed = $valid -and $report.passed -eq $true -and $checks.Count -ge 8 -and
    @($checks | Where-Object { $_.passed -ne $true }).Count -eq 0
$result = [pscustomobject]@{
    StartedUtc = $started.ToString('o')
    FinishedUtc = [DateTime]::UtcNow.ToString('o')
    PackageVersion = $package.Version.ToString()
    AppProcessId = $appProcessId
    ProcessStartedUtc = $processStart.ToString('o')
    ExecutableSha256 = (Get-FileHash -LiteralPath $executable -Algorithm SHA256).Hash
    FreshCompleteReport = $valid
    CheckCount = $checks.Count
    Passed = $passed
    Scope = 'Owned packaged HTTPS fixtures; native playback observer, synthetic media events, bounded stop and stale page rejection. No subscription playback, physical HDR, or Save picker interaction.'
}
$result | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $OutputDirectory 'activation.json') -Encoding UTF8
$result | Format-List
if (-not $passed) { throw 'Playback watch check failed or timed out; inspect the saved report.' }
