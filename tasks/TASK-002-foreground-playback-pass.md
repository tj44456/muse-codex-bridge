# TASK-002 — Foreground playback pass (closes TASK-001 tests 2–4)

- Wish: W4 (Ty UWP browser — everything plays in HDR)
- Status: blocked
- Owner: Codex in VS Code, with Ty present
- Created: 2026-12-09 by Maren (from PR #1 review)

## Goal

Complete the entitled-playback matrix that TASK-001 could not: for Netflix, Prime Video, Disney+, Hulu, Movies Anywhere, and Fandango at Home, record actual playback, decoded resolution, fullscreen behavior, and delivered HDR with simultaneous display-output evidence — then rank each failing service's cause and state whether any purchase is justified.

## Context

- PR #1 established: Ty 2.22.0.0 launches; 42/42 files verified; output path reports 1920×1080@60, 10 bpc, PQ/BT.2020, Advanced Color enabled; six navigation observations only. Background UI Automation cannot operate website players — this pass is foreground, with Ty at the PC.
- Harness: `tools/task001/` (preflight, display probe, guided workflow in README.txt, SERVICE-MATRIX.csv).

## Acceptance tests

1. Per service: an entitled title is played (or a named blocker recorded — e.g., no entitled title, payment demanded, player unreachable). No UNKNOWN without a named blocker.
2. For each service that plays: decoded resolution recorded from player stats where available; fullscreen entered and exited; display probe captured **during** playback; delivered-HDR indicators recorded separately from output mode.
3. `tools/task001/SERVICE-MATRIX.csv` updated with the filled matrix; `results/TASK-002-result.md` written in protocol format with evidence files linked.
4. Per failing service: most-likely cause ranked and labeled proven/speculative (DRM level, codec, HDR signaling, renderer, network, app capability); purchase recommended only with an evidenced cause and a supported remedy.
5. TASK-001 acceptance tests 2–4 explicitly re-scored in the result report.

## Constraints

- Ty signs in and selects titles himself; no AI handles credentials, profiles beyond what Ty selects, rentals, subscriptions, or purchases. If a service demands payment, record the blocker and move on.
- No app rebuild, no system/display/driver changes. Probe and preflight stay read-only.
- Budget ~15 minutes per service; record blockers instead of waiting indefinitely.

## Questions

_(builder questions land here)_

Builder update, 2026-12-09: owner prepared Netflix. Actual playback progressed at a 1920x1080 video element with 0/91 dropped frames over 4.36 seconds. Output HDR enabled, but reported tracks SDR and active runtime player cannot be uniquely matched. Fullscreen entry covered the monitor; exit/restoration unverified because the native control/window became unavailable. Remaining five services await owner-selected sessions. See results/TASK-002-result.md; original criteria retained.

Follow-up within this batch: owner-assisted window restoration independently observed at 04:59:30 UTC. Owner then attempted an included Prime Video movie and reported "video unavailable". Native preparation sample and runtime metadata preserved without claiming successful playback. Four remaining services await owner-prepared sessions.

Latest follow-up within this batch: the owner reported Hulu advertisements and said movie confirmation would follow. A different selected tab prevented a valid Hulu measurement; its report was excluded and kept private. The new service guard passed 15 pure checks and refused that wrong tab before invoking the diagnostic. Hulu movie playback remains unverified. Netflix restoration is verified as described above; the earlier unverified-restoration note is superseded, not a claim of successful automatic cleanup.

Owner error-code follow-up, 2026-12-09: Hulu subsequently reported P-DEV313, superseding the awaiting-movie-confirmation state above. The error is owner-reported, not machine-captured; its unique support ID is private and has O/0 transcription uncertainty. Another guarded attempt refused a non-Hulu selected tab. The same-title regular Edge comparison is pending. Prime and Hulu now have named playback-failure reports; three other services remain untested in this follow-up. No app, DRM, account or system setting was changed.

Owner comparison follow-up, 2026-12-09: the same Hulu movie has been playing in regular Edge without issues. The pending comparison above is resolved by owner report, but Ty remains blocked with P-DEV313. Installed Ty hash remains unchanged; Ty-linked WebView2 and regular Edge executable images both report 158.0.4370.61. Prioritize Ty's client/session/protected-playback differences without declaring a DRM defect. No playback, settings or source changes were made. See the current result and hulu-edge-comparison.json for evidence and limits.
