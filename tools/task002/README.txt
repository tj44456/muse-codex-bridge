TASK-002 FOLLOW-UP CAPTURE - 9 December 2026

Use the existing Ty 2.22 installation and an owner-selected entitled title.
The owner signs in, selects the profile/title and confirms movie versus advert.
Keep that service's tab selected and Ty windowed while sampling. These tools
never navigate, sign in, click Play or purchase anything.

powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Capture-ServicePlayback.ps1 -Service Hulu -PrivateEvidenceDirectory <new-private-F-folder>

Run these examples from this tools folder, replacing angle-bracket placeholders
with new evidence paths. Bypass applies only to that PowerShell process; it does
not change the computer's execution-policy setting.

Services: Netflix, Prime, Disney, Hulu, MoviesAnywhere, Fandango.
This checks the visible address against a fixed HTTPS service allowlist before
invoking the existing pinned local native Playback diagnostic, then checks its
report origin again. A wrong/unavailable tab refuses the diagnostic. A tab
change during the handoff invalidates the result; retain it privately. Review
all reports before publishing. A matched service is not proof of entitlement,
the intended movie, HDR, or successful playback.

The supported local diagnostic dependency is the existing file:
F:\logic-theorist\TyUwpBrowser\tests\Test-StreamingDiagnosticsUi.ps1
It and the installed app are hash-pinned. Inspect changes instead of silently
updating those pins. This is a TYSBOX harness, not a standalone browser package.

powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Collect-DisplayWindow.ps1 -OutputDirectory <new-output-folder> -Samples 10
runs at most 12 hash-pinned, read-only output probes, with a 3-second bound per
probe. Run alongside the playback sample to establish overlapping timestamps.
It measures Windows/driver output mode, not movie HDR or physical luminance.

powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Test-ServiceGuard.ps1
performs 15 pure origin tests with no UI or network calls.
The live wrong-service refusal was separately observed. No successful live
guarded movie capture is claimed until one is recorded.

The temporary fullscreen control harness is not distributed: entry worked,
automatic exit failed, and later owner-assisted restoration was verified.
Use the normal F11 control with the owner present; inspect the resulting window
state. Preserve failed observations and do not replace old evidence files.
