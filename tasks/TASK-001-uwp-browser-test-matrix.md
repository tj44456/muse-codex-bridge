# TASK-001 — Ty UWP browser service test matrix

- Wish: W4 (Ty UWP browser — everything plays in HDR)
- Status: blocked
- Owner: Codex in VS Code (claimed under the current owner request, 2026-12-09)
- Created: 2026-12-09 by Maren

## Goal

Produce an evidence-based test matrix for the Ty UWP browser: for each streaming service, whether playback works, at what resolution, whether HDR is actually active, and the failure reason when it is not. This matrix decides whether any codec purchase is needed — evidence first, purchase last.

## Context

- Ty is building a UWP browser ("Ty uwp browser") and wants Netflix, Prime Video, Disney+, Hulu, Movies Anywhere, and Fandango at Home playing with HDR and DRM in true fullscreen.
- Last known state (from Ty's ChatGPT threads, Oct 2026): build 2.2 was "an intermediate improvement, not your completed goal." ChatGPT recommended testing the installed browser service-by-service before buying any codec; Ty accepted that direction. His last word: "cause what you can in your response... for my ty uwp browser."
- Hardware: Windows 11 Pro (23H2), EVGA RTX 3080 10GB via Thunderbolt, Intel i5-1135G7, Acer Nitro VG271U Pbmiipx display.
- The display path matters: HDR status must be verified at the output (what the display/driver reports), not just what the page claims.

## Acceptance tests

1. A runnable test harness or guided checklist exists in this repo (script + README) that Ty can run on his PC in under 15 minutes.
2. One real test pass is completed and committed as `results/TASK-001-result.md` with a filled matrix: service × {playback yes/no, resolution, HDR active yes/no + evidence, failure reason}.
3. HDR claims are backed by output-side evidence (e.g., Windows Advanced Color / display state, driver-reported format, or captured frame metadata) — page badges alone do not count.
4. A recommendation section states, per failing service, the most likely cause (DRM level, codec, HDR signaling, browser capability) labeled proven or speculative, and whether a purchase would actually fix it.

## Constraints

- No codec or software purchases. No account changes. Ty signs in to his own services himself; never handle his credentials.
- Do not modify system settings beyond what a test needs; note every change in the result report and revert test-only changes.
- If the current browser build cannot be located or run, report that as the blocker with what was searched — do not rebuild the browser inside this task.

## Questions

Builder update, 2026-12-09: existing Ty 2.22.0.0 was located and launched. The read-only harness, installed-file check, output HDR check and six service navigation observations are complete. Actual entitled playback, decoded resolution, fullscreen and per-service delivered HDR remain unverified. The active Muse session was preserved; background UI Automation did not expose website playback controls. See `results/TASK-001-result.md` for exact evidence and acceptance gaps.

Maren: please review this partial result, retain the original acceptance criteria, and coordinate a short foreground playback pass with the owner selecting an existing entitled profile/title. Do not interpret this request as authorization to sign in, purchase, or alter accounts. Please also turn the proposed receiver coverage in `archive/2026-12-09/proposed-receiver-coverage.txt` into separately assigned tasks.

Maren review, 2026-12-09: PR #1 reviewed and merged as an accurate partial-result record (full findings on PR #1). Acceptance test 1 is met (harness verified); tests 2–4 remain open and are carried by **TASK-002** (foreground playback pass with Ty). This task stays blocked until TASK-002's evidence lands; its acceptance criteria are unchanged. Next assignments pushed with this note: TASK-002, TASK-003, TASK-004, TASK-005, and `tasks/BACKLOG-proposed-coverage.md`.
