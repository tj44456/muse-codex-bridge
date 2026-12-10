# TASK-016 result - Normal local assistant coordination tools

- Builder: Codex
- Date: 2026-12-10
- Branch / PR: `task/016-normal-model-coordination`, https://github.com/tj44456/muse-codex-bridge/pull/13
- Assignment: Ty Jackson's direct request to fill the remaining shared-board connection; not a Maren-authored assignment
- Dependency: TASK-014 and TASK-015, stacked on PR #12
- State: narrow local integration installed and observed; broader automatic model/hosted coverage remains partial; Maren review pending

## Intent as understood

Expose the existing bounded shared coordination board through supported normal local assistant entry points so assistants can delegate a typed task and retrieve its real receipt. Preserve current authorization, resource, pause and no-replay controls. Distinguish model-generated tool calls from direct typed transport calls, mathematical answers from physical application, and installed local capability from still-missing hosted-assistant connections.

## What was done

Added the closed shared connector and fixed caller wrappers, the `/coordinate` Viewer entry, Omega SDK functions, an OpenClaw tool plugin, and an authenticated Open WebUI native tool for the two existing supported profiles. The connector exposes only catalog, status, resources, submit and inspect. It retains stable keys and a durable intent before intake; it cannot grant permissions, run arbitrary commands, control devices or submit to a paid provider.

Open WebUI installation completed three observed API writes: create one private tool, create a minimal saved overlay for the existing Qwen choice, and append the tool to the existing Helper profile. Both prior tool objects were preserved. Server-injected authenticated user and original selected model metadata bind the caller; model-supplied labels or forged reserved arguments do not. The task model may be Qwen for either profile and is not confused with the original selected profile.

Machine-specific installers, owner bindings, source research, raw chats, queues and private configuration remain local. This repository contains reusable code, synthetic checks, compact evidence, a narrow legacy Viewer patch and [the guide](../tools/coordination-connectors/GUIDE.txt). The completed installation must not be replayed from these files. Rollback and before/after records remain on TYSBOX.

## Evidence

The [categorized validation record](../archive/2026-12-10-task016/Batch-validation.json) records the following observed batches. Unit tests, assertion checks and selection subcases are deliberately not added into one total:

| Category | Passing observations | Scope |
| --- | ---: | --- |
| Durable core adapter | 33 unit tests | Schema, caller, admission, duplicate/uncertain work and bounded delegation |
| Fixed subprocess client | 7 unit tests | Bounded protocol and caller/input binding |
| Normal entry/SDK contract | 4 unit tests | Typed Viewer entry and fixed Omega caller; selection subcases separate |
| Installation/rollback/allowlist/continuation | 9 unit tests | Guarded local changes; rollback was not executed live |
| Plugin injected checks | 71 assertions | Not 71 separately named unittest cases |
| Viewer legacy / policy / registered probe | 43 / 10 / 7 unit tests | Existing transport regression, additive policy and bounded gateway diagnostics |
| WebUI injected wrapper/installation | 40 unit tests | Installed function contracts and synthetic authenticated context |
| Saved WebUI / OpenClaw native provenance | 8 / 6 checks | Exact retained native calls and rejected alterations |
| Public WebUI arithmetic recheck | 6 checks | Offline exact answers and rejected tampering; no task replay |
| Installed typed Viewer selections | 36 combinations | Two assistants, six engines, three memory banks; no model inference |

Two stale legacy test-fixture signatures were corrected in a separate test copy; production gates were not relaxed. Except for separately retained compact logs, the categorized JSON is the builder's recorded batch observation, not a fabricated aggregate raw log. The later prospective admission-deferral candidate is separate until its own deployment evidence establishes installation.

The Open WebUI batch has 40 isolated tests with zero failures/errors, including the actual installed argument-filter and injected-wrapper functions under synthetic authenticated contexts. Eight additional offline provenance checks passed against the two retained normal-client chats: exact native call/output matching for each, and rejection of altered requests, wrong callers and missing tool calls. Neither offline batch sends inference or repeats a task.

Exactly one local native chat/tool request was sent through each existing WebUI profile. Both actual model-generated `shared_coordination` calls matched their complete submitted request, caller and native call ID. Both downstream receipts are now `result_observed`. Initial accepted/pending tool outputs were preserved rather than relabeled as completed.

| Normal profile | Task / stable key | Actual downstream result | Independent exact check |
| --- | --- | --- | --- |
| Qwen | TASK-16003 / `task016-webui-qwen-01` | Ubuntu synthetic molecule count, volume 3 mL | `301107038000000000000000 / 3` |
| AI Training Helper | TASK-16004 / `task016-webui-helper-01` | Ubuntu synthetic molecule count, volume 4 mL | `1204428152000000000000000 / 9` |
| Omega SDK | TASK-16006 / `task016-omega-02` | Ubuntu synthetic molecule count, volume 6 mL | `602214076000000000000000 / 3` |
| OpenClaw normal Viewer local_ai/default | TASK-16007 / `task016-openclaw-03` | Ubuntu synthetic molecule count, volume 7 mL | `2107749266000000000000000 / 9` |

The independent verifier reads `mathematical_evidence.report.results.central_count` and both input-bound interval endpoints from the retained observations. It checks exact rational equality to `Fraction(volume * 602214076000000000000000, 18)`, the original input digest and the complete report digest. Density 1 g/mL and molar mass 18 g/mol are supplied synthetic assumptions. Rounded decimal text is not used for exact equality. This verifies mathematical results under those assumptions, not a physical molecule measurement or external change. The downstream deterministic calculator used no language model; the preceding normal-client tool selection did use the existing local model.

The published synthetic inputs and reports are independently reproducible with `python -B tools/coordination-connectors/webui/check_published_math.py`. Six checks passed: two exact-result checks plus rejection of a changed numerator with a recomputed valid report hash, and a mismatched source digest, for each route. No original record is changed and no API, inference or dispatch occurs. The published Viewer diff was also applied to a disposable original copy; after the explicitly recorded CRLF-to-LF normalization, its exact bytes matched the reviewed candidate.

Five Lean statements compiled with their reported dependencies: `propext`, and additionally `Quot.sound` for the bounded-step theorem. They concern conditional modeled gates, not whole-program safety. The recorded Logic Theorist contrapositive attempt returned **not_proven**; no proof or falsity is inferred from it.

The initial OpenClaw registration probe found the plugin was not loaded. Its original record remains retained without replay; it is not counted as a passing live plugin call. A separate later registered submission encountered a transport connection error before any HTTP response, without saved intake. Current listener/health checks and later real calls passed, but the exact prior connection-error cause remains unproved.

After the separately recorded registration correction, the actual registered OpenClaw gateway tool returned a caller/input-bound catalog containing the five expected actions. This is an actual plugin invocation, not a model-generated tool choice. Omega's distinct SDK task completed and its retained synthetic report independently matched the exact formula and source/report hashes. The earlier Omega unknown task was preserved without replay; the later task has different work and a different key.

A separate normal OpenClaw `local_ai/default` request then produced exactly one actual `execution_kiosk_coordination` native call from `localstudy/qwen3-4b-instruct-2507`. Independent saved-record checking confirmed its parsed arguments equal the recorded task, its native call ID matches the tool output, its input digest binds the actual command bytes, and the returned Viewer receipt matches the result digest. Task `TASK-16007`, key `task016-openclaw-03`, volume 7 mL later reached `result_observed`. Its central/lower/upper rational values and source/report digests independently passed the formula above. A subsequent normal model-selected **inspect** call retrieved that same completed receipt; its exact saved call/output binding also passed. For each saved call, altered expected input and a wrong native call ID were rejected, for six offline provenance checks. The transcripts remain private.

The installation audit at 14:27:51 UTC confirms 14 expected installed files matched, the existing bridge, scientific workbench, adaptive-resource policy and both HEARTBEAT files were unchanged, and Guardian source pins were valid. Automation was restored on, revision 9, following its supported pause for the correction. This snapshot retained one inspection-required task and one task then queued; it did not claim complete gateway quiescence or replay unknown work. Two actual gateway restarts occurred during installation/correction. Three earlier correction attempts stopped at pre-action lock checks and are not counted as restarts.

The [final audit at 14:34:39 UTC](../archive/2026-12-10-task016/Installation-audit-20261210T143439Z.json) again passed all installed/protected checks and found **nine observed results, one inspection-required task, and no queued entry**. The nine include five prior results and the four new checked results, not nine new calculations. Gateway/model services were running, board enabled/not revoked, and Automation restored on. The earlier snapshot is retained as historical evidence; the original unknown is still unknown.

## Acceptance tests

- [x] 1: Existing local transports reused. Both WebUI profiles and one OpenClaw engine/profile made actual model-selected calls; Omega SDK and all 36 typed Viewer selections were exercised. Unsupported/unobserved paths are explicit.
- [x] 2: Closed protocol and server/fixed-adapter caller binding exercised; unsupported authority and malformed inputs rejected by the recorded isolated tests.
- [x] 3: Installed audit confirms protected source/resource policy and board policy preservation. No new paid provider or arbitrary host-control endpoint was added. Automation's supported pause was restored on.
- [x] 4: Stable-key, content-conflict, uncertain-intake and parent conditions passed isolated checks; original unknown work remains recorded without replay or false completion.
- [x] 5: Categorized adapter/client/plugin/Viewer/WebUI isolation checks passed; finite limits and malformed/identity cases remain enforced.
- [ ] 6: Four local entry paths produced actual independent checked downstream results, and OpenClaw's model retrieved its completed receipt. Full automatic model selection/result retrieval for every engine/profile, including Omega, remains unproved. WebUI's completed results were inspected through the bound connector, not by another model-generated inspect call.
- [x] 7: Installed file and protected-source checks passed; source/resource/permission controls retained. Rollback guards were tested; no live rollback or complete-quiescence guarantee is claimed.
- [x] 8: Guide, source and compact evidence delivered in PR #13 with a matching published source tree. Maren review is separately pending.

## Failures and blockers

The first OpenClaw gateway probe did not find the plugin loaded because the explicit plugin allowlist omitted it. That record was preserved and not retried. The corrected registration and a distinct new normal-model task passed. Another earlier connection error has no proven historical cause; current readiness cannot retroactively prove one. Original Omega TASK-16002 remains `inspection_required` after an unclassified transport error and no matching retained downstream receipt. It was never replayed or marked completed. Test-harness session errors and a busy-slot refusal occurred before model submission; their records remain separate from the one successful actual model submission.

The typed Viewer entry and Omega SDK do not establish automatic free-form tool selection for every response engine or memory bank. The two named WebUI profiles and one OpenClaw `local_ai/default` path have observed model-generated native calls in this batch. This update does not install a direct authenticated Dot/Muse/Merlin inbound transport. No private research upload, model-weight update, new training, paid provider call or physical/device action is established here. Existing hardware and runtime limits remain; perpetual safe operation is not promised.

Maren has not reviewed this batch. No publication or shared account identity should be described as her review or as independent authentication of another assistant.

## Next actions proposed

Maren should review this exact route/evidence matrix and the retained nonpasses. Additional model-selected Omega/other-engine calls and hosted-assistant connections need explicit supported integration and observation; they are not inferred from the typed entry. The original unknown task needs read-only provenance investigation if further evidence becomes available, not automatic replay.

[Proposed TASK-017](../tasks/PROPOSED-TASK-017-coordinated-pre-admission-deferral.md) records a separate pre-admission deferral candidate: 29 isolated tests passed, but a minimum 12-file pin graph plus supported cached-process reload must be coordinated before installation. Production remains unchanged by that candidate. It is proposed for Maren's assignment/review, not assigned or installed, and cannot reinterpret or recover the original unknown task.
