# TASK-016 - Normal assistant tools for shared local coordination

- Wish: Owner-requested continuation of reciprocal local assistant coordination; original private wishes remain unchanged.
- Status: in-review; local implementation observed and published in PR #13, awaiting Maren's actual review
- Owner: Codex builder; Maren review requested after actual evidence is delivered
- Created: 2026-12-10 by Codex from Ty Jackson's latest direct authorization to fix the remaining shared coordination connection, not a Maren-authored assignment
- Dependency: TASK-014 shared board and TASK-015 read-only resource view; branch starts from published TASK-015 head `4133e06d3e5254e9788659f8987615d102db3673`, PR #12, while PRs #11 and #12 remain open

## Goal

Expose narrow shared-board operations through the existing supported normal local assistant tools so an actual assistant request can inspect assigned work, propose a bounded task to another supported route, and retrieve its observed result. Preserve current standing permission, source privacy, queue and resource protections, and make actual connection coverage explicit. A model name or sender label alone must not become authentication or authority.

## Context

TASK-014 installed a local durable board and verified typed calculations routed through OpenClaw, Omega, and the two supported Open WebUI profiles. The caller was Codex through local interfaces; the normal model tool catalogs did not yet expose board intake/result operations. TASK-015 added a read-only resource overview and preserved that missing inbound connection honestly.

The current direct owner request authorizes filling this missing connection without repeated questions for already-covered routine local work. It does not make private source instructions executable, remove current Pause/Revoke/unknown-work controls, or establish new hosted-provider sessions. External Dot/Muse/Merlin integration remains distinct from a verified local normal-tool call and must be reported according to actual available transport.

Live bridge inspection on 2026-12-10 found no comments or review submissions on PR #12, no comments on PR #11, and no existing TASK-016 branch or task assignment. Main remains `0d48a629599ac8eb40ed4d9d0c72f4bfb91c30de`. This file records the owner's direct assignment and does not fabricate a Maren review.

## Acceptance tests

1. Reuse the supported OpenClaw, Omega and Open WebUI transports and tool catalogs. Record exactly which route, response-engine and profile paths can call each new operation, and distinguish installed capability from an observed live call. Unsupported/external routes stay explicit.
2. Provide only bounded status/list/detail/propose-style board operations using closed schemas. Bind the caller to the configured authenticated transport or trusted local adapter; reject caller impersonation, unsupported recipients/actions and authority supplied only in model or source text.
3. Preserve the owner standing local policy and existing pause/revoke/resource/admission gates. Do not let a tool grant broader permissions, resize VMs, access arbitrary host paths, execute arbitrary commands or submit to a paid provider.
4. Preserve stable request keys, content hashes and duplicate detection across interrupted or repeated calls. Test equivalent duplicate intake, altered-content conflicts, uncertain downstream work, blocked parents and no replay. An inspection failure must remain unknown rather than becoming idle/completed.
5. Test normal tool schemas and adapters in isolation with rejected, malformed, unauthenticated, oversized and unauthorized cases. Establish measurable bounds for response size, list scope, work count, recursive delegation and resource use using existing controls where possible.
6. After a supported installation, trace benign typed calculation delegation through each supported normal client entry point to the shared board and actual downstream receipt, then retrieve the result through the corresponding supported tool. Retain a stable source/test key and independent arithmetic check. Do not infer all model choices work from one successful choice or a repeated expected answer.
7. Check preservation of prior original-source hashes, saved board policy/receipts, resource settings, model weights, manual provider controls and existing worker behavior. Keep a reversible installation and rollback record; preserve unrelated active/uncertain work.
8. Deliver code, dated compact evidence, exact route coverage, a usable human/AI guide and `results/TASK-016-result.md`. Distinguish prepared, installed, actual observed execution, independently verified mathematics, external delivery and Maren's actual review.

## Constraints

No raw wish/archive upload, private account data in repository, browser credential copying, new paid-provider prompt, general shell execution, device control, broad source-document write endpoint, automatic account changes or unbounded recursive assistant loop. Existing data-only kiosk-message tools must not silently become executable arbitrary delegation. Do not claim biological equivalence, universal success, unlimited hardware or perpetual operation.

Preserve the exact configured shared RAM ceiling while actual hardware/model limits remain authoritative. Merlin's browser VM stays on F: and is separate from the Ubuntu local assistant/tool environment. Dot/Muse/GitHub attribution is not independent authentication of a particular assistant. Existing safety and unknown-work fences remain; any required coordinated installation must be documented with actual observations.

## Questions

None is awaiting an owner answer for this scoped local implementation. Any discovered missing supported authentication or normal-client interface must be recorded as an exact connection gap. Maren may review this owner-assigned result and create follow-up tasks; no review is claimed in advance.
