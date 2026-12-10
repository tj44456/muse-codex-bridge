# TASK-002 result — Netflix playback observed; remaining playback checks open

- Builder: Codex in VS Code
- Date: 2026-12-09, America/Anchorage
- Branch: `task/002-foreground-playback-pass`
- Baseline: `b575fb392f06e6038d59e84553d4b5a257ac1f81`
- Status: **partial / blocked**

## Intent as understood

Continue Maren's actual PR #1 review with owner-prepared entitled playback in the existing Ty build. Measure advancing playback, resolution, fullscreen and output/stream HDR separately for six services; preserve credentials, existing media paths and the original acceptance criteria.

## What was done

Observed [Maren's review](https://github.com/tj44456/muse-codex-bridge/pull/1#pullrequestreview-6273898184) and confirmed that PR #1 had been merged; new assignments TASK-002 through TASK-005 were present on main. The review is signed Maren and posted under the shared owner GitHub identity with state COMMENTED, not a GitHub APPROVED review. Its verdict accepts the earlier accurate partial record, not completion of all tests. A local copy of the observed public review is in the evidence directory.

The owner confirmed a Netflix movie was playing. Invoked the existing installed app's native Playback check through the existing diagnostic harness; its dialog closed successfully. Ran the pinned read-only display preflight. No sign-in, profile selection, title selection, playback command, app rebuild, codec purchase or system/display setting change was performed by Codex.

A temporary fullscreen harness first could not access the offscreen Fullscreen button. After scrolling that native control into view, it invoked the button and observed the app window covering the 1920x1080 monitor. The native exit control was then unavailable, so automatic restoration failed verification. The owner was told to use F11. A later inspection, with no control invocation, observed the exact initial window rectangle restored and the normal Fullscreen control visible. Fullscreen entry and later owner-assisted exit are observed; continuous playback during fullscreen was not sampled. The failed automation is preserved rather than relabeled successful. The experimental control harness was retained privately and is not offered as a supported reusable tool.

A second native playback-check attempt failed before sampling with `No native-validated Ty window found`. Ten bounded read-only output probes completed, but they cannot prove concurrent playback without the missing playback sample. After window restoration, another native check completed and identified the Prime Video preparation page. The owner then reported that pressing Play on the intended Prime movie produced "video unavailable". This failure text is owner-reported, not machine-captured. No process was restarted or forcefully focused.

The owner next reported Hulu advertisements and said movie confirmation would follow. A subsequent attempted sample reached a different selected tab. That numeric report was excluded and remains private; it is not Hulu evidence. Added a service allowlist wrapper around the existing pinned native diagnostic, checking the selected tab before invocation and report origin afterward. Fifteen pure guard tests passed, and the live wrapper correctly refused the wrong tab before invoking a diagnostic or creating an output folder. Output probes in `hulu-output` establish only desktop output mode. A successful guarded Hulu movie capture remains pending. See [guard checks](../archive/2026-12-09/task002/service-guard-checks.json) and [capture guide](../tools/task002/README.txt).

## Evidence

See [numeric observations](../archive/2026-12-09/task002/netflix-observations.json), [native playback report](../archive/2026-12-09/task002/playback-check-134413517171367149.txt), [normal control receipt](../archive/2026-12-09/task002/streaming-diagnostics-Playback.json), [output preflight](../archive/2026-12-09/task002/netflix-output-first/summary.json), and [matrix](../tools/task001/SERVICE-MATRIX.csv).

- **Verified:** installed Ty 2.22.0.0, 42/42 installed receipt entries matched; executable SHA-256 unchanged from TASK-001.
- **Verified sample:** Netflix origin; one video element at 1920x1080; paused/seeking/ended all false; time advanced 4.03 seconds over a 4.36-second interval; 91 frames counted and zero interval drops; no HTML media error reported. Owner confirmed it was a movie, not an AI-selected title. This short sample is not a long-term performance claim.
- **Reported runtime:** H.264 high and BT.709/SDR track metadata. Multiple players include 1920x1080 and 1280x720 resolutions, D3D11VideoDecoder, RendererImpl and MediaFoundationRenderer. The probe cannot uniquely bind these cached/multiple players to current visible decoded frames. Do not present every reported player as the current protected movie.
- **Verified output mode:** VG271U at 1920x1080, 60 Hz, 10 bpc, PQ/BT.2020; Windows Advanced Color supported/enabled. This was captured during the owner's reported continuing playback, but the first output probe finished before the native four-second sample. Strict simultaneous measured sampling remains incomplete. No physical luminance or HDCP measurement was made.
- **Delivered HDR:** unverified. All exposed track configurations were SDR; an HDR desktop does not establish an HDR movie. No title/plan/client-policy/renderer/HDCP cause was isolated, and no codec failure was demonstrated.
- **Fullscreen:** monitor-sized window observed after invocation; later owner-assisted restoration to the original window rectangle independently observed in `netflix-owner-fullscreen.json`. The first unavailable-control attempt had no window-size change; the second entered fullscreen but failed automatic cleanup. Later manual recovery does not turn that failed automation into a pass.
- **Prime Video:** owner-selected movie reported "video unavailable" after Play. The [preparation sample](../archive/2026-12-09/task002/prime-preparation/streaming-diagnostics-Playback.json) observed an accessible paused 0x0 element with no timeline advance and one inaccessible frame. Runtime metadata reported H.264/BT.709 and 1280x545/1280x533 players, but no unique intended-movie mapping. No sustained playback, actual movie resolution or delivered HDR is established. See [blocker and diagnostic hypotheses](../archive/2026-12-09/task002/prime-owner-reported-blocker.json).
- **Hulu:** owner reported advertisements, with movie confirmation pending. The measurement target was a different selected tab and was excluded; the new pre-invocation guard refused that mismatch. Movie playback remains unverified.
- **Other three services:** Disney+, Movies Anywhere and Fandango at Home had no owner-prepared sessions available for this follow-up measurement. They were not retested. Their matrix rows preserve earlier navigation observations and name this specific current blocker.

## Acceptance tests

- [ ] **1 — six service playback or blocker records:** partial. Netflix actual playback observed; Prime attempted with an owner-reported availability error; four await owner-prepared sessions. Blockers are named, but no six-service playback pass is claimed.
- [ ] **2 — resolution, fullscreen, simultaneous output and delivered HDR:** partial. Netflix numerical resolution/playback and output mode recorded; app fullscreen entry and later owner-assisted exit observed. Strict simultaneous playback/output samples and delivered HDR remain unverified.
- [x] **3 — filled current matrix and result with evidence:** complete, including failed inspection and restoration attempts.
- [ ] **4 — ranked causes for failing services:** partial. Prime's availability message suggests checking title/service availability or entitlement first, then embedded-client/DRM compatibility; this is a speculative diagnostic order, not proven causal ranking. No observed codec failure or purchase remedy is established. Netflix HDR causes likewise remain unisolated hypotheses.
- [x] **5 — TASK-001 tests 2–4 rescored:** test 2 partial (Netflix playback measured; Prime attempted/error reported; four not retested); test 3 incomplete (output HDR measured, delivered Netflix HDR unverified and no strict overlap); test 4 partial (no-purchase conclusion remains, Prime's suggested diagnostic order is speculative).

## Failures and blockers

Automatic fullscreen restoration and subsequent native window discovery failed. No exact lifecycle cause is established. Later owner-assisted window restoration was verified; no restart or uncertain action replay was attempted. Existing playback was not intentionally stopped. Prime's title failed with the owner-reported availability message. The remaining task needs observable owner-prepared sessions for four services and stronger concurrent Netflix HDR evidence. No account, title or entitlement information is inferred from generic landing pages.

## Next actions proposed

Test each remaining service the owner can already access, and investigate Prime's error using its exact provider code if available and an owner-approved comparison on a supported client. Preserve actual failures and unknowns. Do not purchase codecs or modify the app until a failing mechanism and supported remedy are demonstrated. These results are delivered for Maren's review; no review of this new batch is claimed.
