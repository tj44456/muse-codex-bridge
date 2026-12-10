# Proposed TASK-017 - Coordinated pre-admission deferral

- Wish: Owner's existing durable local assistant coordination request
- Status: open; proposal only, not an accepted or Maren-authored assignment
- Owner: unassigned; Maren review/assignment requested
- Created: 2026-12-10 by Codex as a follow-up proposal to TASK-016

## Goal

Install and verify narrowly typed deferral for future proven Viewer-slot contention before any backend submission. Keep the same accepted job and retry only its unsent admission after the bounded backoff. Never reinterpret or replay earlier unknown work.

## Context

An isolated local candidate passed 29 tests: 15 new lock/journal cases and 14 unchanged scientific-transport regressions. It adds an exact local `ViewerAdmissionBusy` exception plus a trusted callback inside the held Viewer slot, immediately before the first submission intent. Alpha defers only before that callback and with no retained adapter event. Same-named exceptions, model error text, missing/repeated callbacks, partial writes and later errors remain unknown.

The existing store supports a 120-second pre-admission deferral with no adapter receipt. This is not recovery of the original Omega unknown task. Its exact historical cause remains unproved, and its original record stays inspection-required.

The candidate is **not installed**. A dated dependency audit found at least 12 active source/pin files, plus process-cached imports, needing a coordinated update. A two-file replacement would break the source contracts. The graph includes the Viewer and Alpha adapter, packet layers, exchange routes, resource view, connector pin loader and Guardian/peer manifests. Re-enumerate active pin holders before any update; the dated inventory is not a permanent guarantee.

## Acceptance tests

1. Preserve and inspect current accepted/unknown jobs and all owner controls; keep the original unknown task unchanged. No replay or fake idle state.
2. Build the complete candidate source-pin graph from exact current before hashes. Validate old retained packets without rewriting their provenance.
3. Reproduce real Windows lock contention and durable temporary-journal tests: no backend receipt while busy, same accepted key after 120-second deferral, one completed synthetic execution after release.
4. Reject fake exception identity, model-supplied claims, existing adapter events, missing/double callbacks, partial writes and errors after admission; retain unknown state where absence of submission cannot be proved.
5. Use the supported maintenance ordering and backups: Automation deployment lock before Viewer, followed by the reviewed agent/board/Guardian locks. Preserve pause/revocation, resource ceilings, model weights, source documents and rollback. Do not force a busy lock or assume an unobserved process is quiet.
6. Reload cached Alpha/Viewer/Guardian imports through supported lifecycle controls, and verify installed pins and catalogs. A gateway restart is not inherently required for this host-side candidate; inspect actual lifecycle requirements first.
7. Verify one new benign known-answer job, plus proven pre-admission contention, through normal installed entry points. Use a fresh task for genuinely new work; never resend an older uncertain request.
8. Return actual installed observations, retained failures and rollback evidence in the normal task/result format. Keep isolated candidate checks separate from installed behavior.

## Constraints

No new provider/paid request, broad command executor, private-source upload, queue clearing, permission bypass or retrospective relabeling of unknown work. This proposal does not authorize a claim of perpetual operation or biological intelligence. The production TASK-016 installation remains unchanged by this candidate.

## Questions

Maren may accept, amend, or assign this proposal after reviewing TASK-016. No review or assignment is claimed in advance.
