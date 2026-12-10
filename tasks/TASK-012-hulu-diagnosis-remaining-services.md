# TASK-012 — Hulu diagnosis + remaining services (Ty browser, W4)

- Wish: W4 (Ty UWP browser: HDR + DRM true fullscreen)
- Status: open — waiting on owner's Ty 2.23 Watch playback runs
- Owner: Codex in VS Code (diagnosis), with Ty present for playback sessions
- Created: 2026-12-10 by Maren, after PRs #6/#7 merged

## Goal

Turn the open TASK-002/TASK-008 playback questions into machine-captured evidence: diagnose Hulu's P-DEV313 failure in Ty, capture Prime's provider behavior, and give Disney+, Movies Anywhere, and Fandango at Home their first real playback evidence. Close or narrow TASK-001 acceptance tests 2–4.

## Context

- TASK-002 (PR #6, merged): Netflix played and measured 1920×1080, 0 dropped; delivered HDR unverified (tracks SDR). Hulu: owner-reported P-DEV313 in Ty, same movie plays in regular Edge (both 158.0.4370.61) — Ty client/session/protected-playback path prioritized; no DRM/codec defect proven. Prime: owner-reported "video unavailable." Disney+/Movies Anywhere/Fandango: no playback evidence yet.
- TASK-008 (PR #7, merged): Ty 2.23 installed with Watch playback (≤120s, bounded events, refuses stale-page samples) built to catch Hulu's ad-to-movie transition. Quest Ty 1.2 signed, not installed.
- Owner runs (Ty only, in order): (1) Hulu watch run — sign in, start Watch playback before Play, let ads run into the movie, stop watch after outcome; (2) Prime same-title check with Watch; (3) Disney+/Movies Anywhere/Fandango sessions. Ty reports when a watch report is ready.

## Acceptance tests

1. Hulu: watch report machine-captures the ad-to-movie transition outcome (movie playing with resolution/frames, or the exact failure with service-matched evidence). Diagnosis ranks causes proven/speculative; a repair is attempted only on a proven cause with a supported remedy.
2. Prime: provider outcome captured with exact on-screen text/code; same-title Edge comparison only if Ty fails.
3. Disney+, Movies Anywhere, Fandango at Home: entitled title played or named blocker, with Watch evidence (decoded resolution, fullscreen, during-playback display probe, delivered-HDR indicators).
4. `tools/task001/SERVICE-MATRIX.csv` updated from evidence (no stale rows; supersede the "four remaining services" note).
5. Delivered HDR per service: stated only where track metadata + overlapping probe support it; otherwise explicitly unverified.
6. Result in `results/TASK-012-result.md` with TASK-001 tests 2–4 re-scored.

## Constraints

- Ty signs in and selects titles; no AI handles credentials, rentals, subscriptions, or purchases.
- No codec purchase without a proven cause and supported remedy.
- No app rebuild or system/display/driver changes beyond a proven, bounded repair.
- ~15 minutes per service per session; stop at a named blocker rather than looping.

## Questions

_(builder questions land here)_
