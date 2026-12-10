# TASK-015 — Shared resource and VM view for supported assistant selections

- Wish: Owner-requested continuation of the assistant coordination and portable resource-policy scope; private source wishes remain unchanged.
- Status: in-review
- Owner: Codex builder; Maren review requested after measured evidence is delivered
- Created: 2026-12-10 by Codex from Ty Jackson's latest direct assignment in Build autonomous device receiver, not a Maren-authored task
- Dependency: installed TASK-014 coordination capability; this branch starts from published TASK-014 head `3d9e703c676a0ac40996af03e077cd4b210d72f3`, whose PR #11 is still open

## Goal

Add a read-only, per-route/model/learning-profile resource and VM view to the existing coordination app. Reuse the shared Assistant Viewer policy and actual local observations, preserve its large configured RAM ceiling, and show what can actually apply on the current host and guest. Keep existing dispatch enforcement and original controls intact.

## Context

The installed shared resource policy currently records a portable ceiling of `637050000000 MiB`. That setting is a requested upper ceiling, not installed RAM or a VM allocation. An additive view must preserve the number without overflow, synthetic resource creation, hidden resizing or claims that local settings govern hosted provider limits.

The owner clarified this request as the setup with the high RAM-ceiling controls. This identifies the existing shared Viewer policy and Ubuntu-backed local routes. The local Viewer calculator path uses ExecutionKiosk-Ubuntu. Merlin has a separate VM on F:. Their resource contexts must remain distinct; no route is redirected.

The existing mutual-board intake is local CLI/UI/fixed Python API; TASK-014 recorded that normal model catalogs do not yet expose its board operations. This display addition must not be reported as solving that separate missing model-originated integration or authenticating a new Dot/Muse/Merlin connection.

## Acceptance tests

1. Read and preserve the exact shared configured ceiling, current mode/reserves and previous source hashes. Accept the existing large finite number without treating it as available physical RAM or changing the policy.
2. Report actual host RAM and observed guest limits separately, with observation scope and unavailable measurements explicit. Show the selected execution environment; do not resize a VM, start a stopped guest for display purposes or redirect an existing route.
3. Cover every currently supported local Viewer route/response-engine/default-male-female learning-profile selection, plus the supported fixed Open WebUI profiles. Derive choices from existing catalogs; distinguish unsupported or external choices honestly.
4. Reuse existing resource calculations and admission policy before adding new logic. Show configured versus effective context/output/training guidance only where applicable, preserving backend/model limits and actual physical-resource bounds.
5. Keep training mapping accurate: configuration/reference values are not completed training, actual allocation, hosted model weight changes or unlimited tokens. Unsupported mappings remain unknown or not applicable.
6. Exercise read-only reports with representative small and very large ceilings, low-resource/missing-guest cases and actual selectors. Confirm no queue submissions, policy writes, paused-state changes, paid-provider calls, original-source edits or model-weight changes.
7. Keep the current worker, Pause/Resume/Revoke, Guardian, unknown-work/no-replay controls and existing app behavior. Record any deployment dependency and live-read-only observations separately from isolated tests.
8. Deliver a dated result, usable guide and compact sanitized evidence. Distinguish display/configuration validation from executed jobs, measured performance, physical application and actual Maren review.

## Constraints

No VM resizing, reboot, forced restart, new provider prompt, remote account operation, copied credential, changed source wish text, model training or automatic external submission. Keep private source documents and raw export passages local. Do not inflate resources, remove model/backend limits or turn the configured ceiling into proof of available capacity. A read-only display is not a replacement for current dispatch checks.

## Questions

The owner clarified the high-ceiling setup as recorded above. Different execution stages remain explicit. A new model-originated board-tool integration remains a separately scoped proposal from TASK-014.

The running-list check and WSL telemetry probe are not atomic. The implementation skips an observed stopped guest and contains no explicit start/restart, but a concurrent guest shutdown can cause WSL to start it implicitly at probe time. Acceptance test 2's absolute no-start condition is not proved; the result preserves that limitation.
