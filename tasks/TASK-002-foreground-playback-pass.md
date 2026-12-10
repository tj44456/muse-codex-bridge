# TASK-002 — Foreground playback pass (closes TASK-001 tests 2–4)

- Wish: W4 (Ty UWP browser — everything plays in HDR)
- Status: open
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
