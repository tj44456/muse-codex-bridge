TY TASK-001: GUIDED SERVICE PLAYBACK AND HDR CHECK
9 December 2026, America/Anchorage

Purpose
Test the existing Ty installation on this PC, one service at a time. A successful
website load is not successful playback. An HDR desktop is not an HDR stream.
The supplied display probe reads Windows Advanced Color and DXGI output state;
it does not change display settings or prove the screen's physical calibration.
An exit code alone is insufficient: the preflight requires valid active output
and successful target Advanced Color records. A valid HDR-disabled output is
reported as HDR disabled, not as an inspection failure or HDR success.

Run the read-only preflight (normally under one minute):
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\ReadOnly-Preflight.ps1
This creates a fresh evidence folder beside the script, checks the installed
payload against its build receipt, and runs the pinned read-only output probe
with a 30-second limit. No credentials, purchases or settings changes are needed.
The script refuses to overwrite existing evidence. ExecutionPolicy is scoped to
this one PowerShell process. Do not change machine policy.

Guided pass: up to 15 minutes when services are already signed in
0:00-1:00 Run the preflight. Open existing Ty. Verify installed version and record
the output display, Advanced Color enabled state, bits per channel, and color
space. Stop rather than install/rebuild if the existing app cannot run.
1:00-13:00 Allow up to 2 minutes for each service: Netflix, Prime Video, Disney+,
Hulu, Movies Anywhere, Fandango at Home. Use the ordinary Streaming links or
address bar. Do not log in automatically; Ty signs in himself. If sign-in,
subscription, entitlement, an update or purchase blocks a service, record it and
skip it within that service's 2-minute limit. Never purchase a title for this test.
For each available service, select a title already included in Ty's entitlement.
Confirm the intended movie rather than an advert/preview. Start playback, enter
the app's normal Fullscreen control, and record whether fullscreen is actually
observed and playback advances. In Playback check, wait 4 seconds and Save a copy.
Record time/frame progress, actual decoded width/height, errors and any available
renderer/codec/color metadata. Do not infer HDR from HEVC or an HDR badge alone.
Run the read-only preflight again while that title is actually playing. Combine
delivered PQ/HLG/source metadata with output-side HDR evidence before marking HDR
as observed for that service. If source metadata is missing, mark UNKNOWN even
when Windows HDR is enabled. Do not alter DRM or intercept license payloads.
13:00-15:00 Save the service matrix, restore any test-only app choices, and record
the restoration. Keep reports local; omit account names, cookies, keys, credentials,
private browsing content and signed URLs from any GitHub result.

Matrix fields (each of six services)
Service; title reference kept locally; playback YES/NO/UNKNOWN; observed seconds;
decoded resolution; fullscreen YES/NO/UNKNOWN; delivered HDR YES/NO/UNKNOWN;
timestamped output evidence path; error code or blocker; cause PROVEN/SPECULATIVE;
purchase recommendation and evidence. UNKNOWN means not established, not failure.

Boundaries
A complete successful pass is not promised within 15 minutes when login, download,
network or entitlement is missing. The bounded pass records those blockers. A
current Windows HDR setting cannot establish HDR delivered by any named service.
No codec purchase is recommended without evidence it fixes the actual failure.
An older successful Netflix Edge test does not validate Ty's embedded WebView2.
Inspect-Service-LandingPages.ps1 is a separate optional fixed 6-homepage diagnostic;
run it only on an unused ty:start tab and leave Ty unused until it finishes.
It requires the explicit switch -UseCurrentTyTabForTest and refuses to navigate
unless the initial address is exactly ty:start. Example:
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Inspect-Service-LandingPages.ps1 -OutputDirectory .\evidence\new-landing-pass -UseCurrentTyTabForTest
It changes that explicitly approved current tab and leaves it on Ty start. It
does not play media. It records only known generic UI markers, never page bodies.
Do not use Ty during this optional test: concurrent navigation would invalidate
its observations and could cause the test to navigate the tab you are using.
