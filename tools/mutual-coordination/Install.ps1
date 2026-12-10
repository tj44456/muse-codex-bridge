$ErrorActionPreference = 'Stop'
$appTarget = 'F:\logic-theorist\execution-kiosk-agents\mutual-coordination-20261210'
$stateTarget = 'F:\ExecutionKiosk\Integrations\MutualCoordination'
$taskName = 'Mutual Assistant Coordination Worker'
$python = 'C:\Python314\python.exe'
$pythonWindowless = 'C:\Python314\pythonw.exe'
foreach ($file in @($python, $pythonWindowless, (Join-Path $appTarget 'exchange_core.py'), (Join-Path $appTarget 'exchange_routes.py'), (Join-Path $appTarget 'exchange_cli.py'), (Join-Path $appTarget 'exchange_app.py'), (Join-Path $appTarget 'exchange_worker.py'))) {
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { throw ('Required file missing: ' + $file) }
}
$existingTask = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
if ($existingTask) { throw 'This coordination task already exists. Inspect the existing installation; do not overwrite or restart it.' }
$shortcutPath = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Mutual Assistant Coordination.lnk'
if (Test-Path -LiteralPath $shortcutPath) { throw 'Shortcut already exists; preserved it.' }
foreach ($location in @($stateTarget,$appTarget)) {
    $directory = [IO.DirectoryInfo]::new($location)
    while ($null -ne $directory) {
        if ($directory.Exists -and ($directory.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Installation location or parent is redirected; preserved it.' }
        $directory = $directory.Parent
    }
}
if (-not (Test-Path -LiteralPath $stateTarget)) { New-Item -ItemType Directory -Path $stateTarget | Out-Null }
$stateItem = Get-Item -LiteralPath $stateTarget
if ($stateItem.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'The new private state location must not be redirected.' }
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
& icacls.exe $stateTarget '/inheritance:r' '/grant:r' ('*' + $identity.User.Value + ':(OI)(CI)F') '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Unable to set privacy on this new state directory.' }
& $python -B (Join-Path $appTarget 'exchange_cli.py') initialize
if ($LASTEXITCODE -ne 0) { throw 'Standing-policy initialization failed; no scheduler installed.' }
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($shortcutPath)
$shortcut.TargetPath = $pythonWindowless
$shortcut.Arguments = '-B "' + (Join-Path $appTarget 'exchange_app.py') + '"'
$shortcut.WorkingDirectory = $appTarget
$shortcut.Description = 'Shared local assistant tasks, saved standing permission, pause and receipts'
$shortcut.Save()
$action = New-ScheduledTaskAction -Execute $pythonWindowless -Argument ('-B "' + (Join-Path $appTarget 'exchange_worker.py') + '"') -WorkingDirectory $appTarget
$logon = New-ScheduledTaskTrigger -AtLogOn -User $identity.Name
$recurring = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 1)
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 5)
$principal = New-ScheduledTaskPrincipal -UserId $identity.Name -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger @($logon,$recurring) -Settings $settings -Principal $principal -Description 'Process bounded local assistant handoffs under saved standing permission. Preserve pauses, unknown work and existing resource gates.' | Out-Null
Start-ScheduledTask -TaskName $taskName
@{app=$appTarget; state=$stateTarget; shortcut=$shortcutPath; scheduled_task=$taskName; start_requested=$true; existing_services_restarted=$false} | ConvertTo-Json
