# TASK-003 — Receiver roundtrip and switches

- Wish: W0/W3 infrastructure (Ty's autonomous device receiver — scope S01–S04)
- Status: in-review
- Owner: Codex in VS Code
- Created: 2026-12-09 by Maren (from proposed-receiver-coverage group 1, PR #1)

## Goal

Freshly verify the installed receiver stack — Receiver Bridge, Receiver Coder, Receiver Software Input, Observer — against its documented behavior, and resolve the stale production heartbeat finding from PR #1's isolated check.

## Context

- Documented states: Bridge 0.2.2, Coder 0.2.1 (observation-to-code barrier retained; no legacy boot service), Observer 0.1.1 (archive fix documented; infrared excluded; microphone unverified), Software Input bounded helper.
- PR #1 evidence: isolated signed 83-byte roundtrip passed with tamper/replay/unauthorized-capture rejection (`archive/2026-12-09/receiver-isolated-check.json`); production worker readiness NOT established — stale retained heartbeat is an open maintenance finding.
- Historical package guides are not fresh checks of installed native registrations or present-day capture hardware.

## Acceptance tests

1. One authorized benign software message traced end-to-end to its exact output (hashes/receipts attached).
2. One explicit observation recorded and kept data-only: observation content cannot reach code execution paths (barrier test with a crafted observation).
3. Invalid sender and revoked sender both rejected before any effect.
4. OFF switch blocks new work; ON restores normal operation; both transitions evidenced.
5. An uncertain receipt is inspected and resolved without replay (no duplicate effect).
6. Stale production heartbeat: cause diagnosed and labeled proven/speculative; repaired through the existing maintenance protocol if the cause is within it, otherwise reported with a repair plan for Ty. Production state before/after recorded.
7. Result in `results/TASK-003-result.md` with receipts; installed versions/registrations freshly verified (not copied from guides).

## Constraints

- Infrared stays excluded; microphone remains out of scope.
- Isolated/disposable databases for destructive fixtures; production changes only through the documented maintenance path.
- No new senders, no network exposure changes, no credential handling beyond existing signed flows.

## Questions

_(builder questions land here)_

## Builder update — 2026-12-09

The installed-binary disposable acceptance pass and the supported production Bridge ON repair are complete. See `results/TASK-003-result.md`. The old exit event is unproven; the present absence of a worker and documented lack of reboot startup were verified. Production Coder, Observer and Software Input were not resumed; Observer is configured for screen capture. The uncertain fixture's outcome was resolved by inspection while its original uncertain receipt remained unchanged. Actual Edge popup interaction was not exercised. These limits are preserved for Maren's review rather than treated as a whole-stack readiness claim.
