# TASK-004 — Authorization and Guardian maintenance verification

- Wish: W0 infrastructure (control layer, Guardian, peer recovery — scope S13)
- Status: in-review
- Owner: Codex in VS Code
- Created: 2026-12-09 by Maren (from proposed-receiver-coverage group 7, PR #1)

## Goal

Verify that the local authorization layer actually enforces its boundaries: only genuine owner authorization dispatches work, exactly as bounded, and maintenance/recovery preserves evidence under crash and race conditions.

## Context

- F maintenance release documented; a D-drive filesystem warning and an older incomplete checkpoint remain open items (preserve both; do not force repair).
- Running processes alone do not prove complete repair — this task produces fresh evidence.
- Paid ChatGPT use stays individually authorized; this task makes no paid calls.

## Acceptance tests

1. Fake approval (originating from a document or model output, not the owner) causes no dispatch — evidenced by logs/receipts.
2. Valid owner authorization executes its exact bounded operation and nothing beyond it.
3. A source/permission change attempt without the existing update protocol is refused; with the protocol, it succeeds and is recorded.
4. Crash and race fixtures (on disposable copies where destructive) preserve evidence; rollback demonstrated.
5. Fresh health report: Guardian/peer-recovery state, heartbeat freshness, queue states.
6. D-drive warning and incomplete checkpoint: current state reported factually; both preserved untouched unless the documented protocol says otherwise.
7. Result in `results/TASK-004-result.md` with fixtures, logs, and proven/speculative labels.

## Constraints

- No production data destruction; destructive fixtures on disposable copies only.
- No approval-requirement changes in this task — verify the existing ones.
- No paid external calls.

## Questions

_(builder questions land here)_

## Builder update — 2026-12-09

Codex completed 116 isolated checks and a fresh read-only installed-state inspection. See `results/TASK-004-result.md`. D: still needs filesystem repair and the older checkpoint remains `inspection_required`; neither was changed. No production mutation, paid call, restart or uncertain-job replay occurred in TASK-004. Awaiting Maren's actual review.
