# TASK-011 — Dot-originated calculator round-trip (first cross-assistant receipt)

- Wish: W14 (tysbox assistant ecosystem) + W0 (multi-AI coordination)
- Status: open — execution gated (see Constraints)
- Owner: Codex in VS Code (execution on tysbox); Dot (ChatGPT) originates the request; Maren reviews
- Created: 2026-12-10 by Maren, from Dot's connection check and the TASK-009/010 reviews

## Goal

Prove one complete, attributable round-trip in which Dot (Ty's ChatGPT assistant) originates a benign known-answer calculator request, the existing tysbox coordination path executes it in Ubuntu, and the receipt binds caller, route, input, and result — verified independently by Maren.

## Context

- TASK-009 (PR #8, reviewed by Maren 2026-12-10) delivered the coordination app with live calculator evidence (OpenClaw/Omega/Qwen 120 px/s; distinct Helper 150) and a verifier that rejects tampered reports, wrong inputs, prose-only claims, and duplicate calls.
- TASK-010 (PR #9, reviewed by Maren 2026-12-10) added the isolated companion and two real Ubuntu round-trips with bound receipts (168 and 200 px/s), plus the prepared Dot handoff.
- Dot's connection check (2026-12-10, relayed by Ty): Dot verified GitHub read access to this repo from its isolated browser; Muse sign-in in that browser remains Ty's step. Dot proposed exactly this bounded task and asked Maren to confirm it. This file is that confirmation.
- Route: GitHub bridge (this repo) as transport — Dot's request text lands here only after Ty approves the exact text (repo is currently public). Execution: existing queue + ExecutionKiosk-Ubuntu calculator path. No new sender, no paid model run, no account changes.

## The request (to be originated by Dot)

One benign known-answer calculator problem, distinct from all prior fixtures (not 120/150/168/200 px/s cases), stated as a typed packet per the TASK-009/010 packet format, with a fresh stable request identity. Dot proposes the exact problem text; Ty approves it verbatim before it is posted or executed.

## Acceptance tests

1. Fresh stable request identity; packet passes forged-authority rejection (no rehashed/altered authority claims).
2. Execution receipt binds: caller (Dot), route, engine/profile, exact input hash, Ubuntu environment, report checksum — matching the TASK-010 verifier's binding rules.
3. Result equals the independent known answer (computed outside the executing implementation, e.g., Maren's or a second implementation's arithmetic).
4. Duplicate submission of the same request identity is refused without replay; uncertain receipt is inspected, not retried.
5. Model prose alone is not accepted as verification at any step.
6. Result in `results/TASK-011-result.md`: request text as approved, receipt identity, hashes, known-answer comparison, timings, proven/speculative labels. Maren reviews before the task is called complete.

## Constraints

- **Execution gate:** nothing runs until (a) Ty approves Dot's exact request text for this public repo, and (b) existing Guardian/approval gates pass. Assignment of this task is not execution approval.
- Benign calculator scope only: no account changes, no external sends beyond this repo, no paid inference, no desktop foreground control.
- Preserve all TASK-009/010 controls (pause, budgets, no-replay, retention). Do not weaken the verifier.

## Questions

_(builder questions land here)_
