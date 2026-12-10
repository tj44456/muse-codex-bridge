# TASK-015 result - Shared VM and model resource overview

- Builder: Codex
- Date: 2026-12-10
- Branch / PR: `task/015-coordination-resource-view`, https://github.com/tj44456/muse-codex-bridge/pull/12
- Assignment: Ty Jackson's direct continuation request, clarified as the existing high RAM-ceiling setup; not a Maren-authored assignment
- Dependency: PR #11, `task/014-mutual-coordination`; this is a stacked change on that published implementation
- State: installed read-only addition; narrow acceptance partly met; Maren review pending

## Intent as understood

Make the existing Ubuntu-backed assistant resource policy visible for every supported local engine and learning-memory selection, retaining the very large configured ceiling and enforcing the distinction between requested settings and observed physical resources. The current policy already covered this setup. This change adds an on-demand overview and checks; it does not create extra RAM, new model training, or full autonomous cooperation between all named assistants.

## What was done

Added `tools/vm-coordination/` with a read-only report builder, bounded guest telemetry reader, fixed loader, installer/rollback, tests, guide and formal checks. Installed its counterpart in `F:\logic-theorist\execution-kiosk-agents\vm-coordination-20261210`. Added a `resources` CLI operation and **VM and model resources** button to the existing Mutual Assistant Coordination app. Only its `exchange_cli.py` and `exchange_app.py` were replaced, and a pinned `vm_view.py` loader added. The reviewed update source and installed bytes match.

The UI opens a fresh resource report without task submission. The shared policy, existing board permissions/five receipts, original model/source files, queue controls and model weights were preserved. No gateway restart, VM resize/migration, new provider request, new inference or training occurred. Existing pause/unknown-work/no-replay handling remains active. Installer backups and the journal remain local; rollback checks matching installed hashes before restoring the two prior entry points. The repository contains the reviewed installer source, not a generic installer for arbitrary machines or a request to replay the completed installation.

Use the existing desktop shortcut and its new button when the desk next opens, or the installed command in [GUIDE.txt](../tools/vm-coordination/GUIDE.txt). Existing automatic work does not depend on opening this view.

## Evidence

The [39-check summary](../archive/2026-12-10-task015/Verification-summary.json) records:

| Check batch | Passed | Failed | Scope |
| --- | ---: | ---: | --- |
| Focused resource, guest telemetry, view and entry-point tests | 35 | 0 | Huge finite ceilings, small/missing/stale/malformed observations, route mappings and read-only behavior |
| Disposable rollback preservation/change rejection | 3 | 0 | 0.099 seconds; isolated restore behavior |
| Installed busy-Pause regression | 1 | 0 | 0.006 seconds; existing control behavior |

The first batch has [raw test output](../archive/2026-12-10-task015/Focused-tests.log). The latter two are retained as the builder's observed-batch summary, not additional raw logs or a physical power-loss test.

The [installed verification](../archive/2026-12-10-task015/Postinstall-verification.json) confirms a real `resources` command returned an available report; its source files and unchanged baseline checks passed. This is an actual installed CLI observation, not a fresh model-generation/training test or a visual click-through of the new button.

The [selected report](../archive/2026-12-10-task015/Selected-installed-resource-view.json) records revision 10, portable mode, exact `637050000000 MiB` configured ceiling, `8192 MiB` reserve and four owner CPU threads. At that sample:

| Item | Observed or calculated value |
| --- | ---: |
| Windows total / available memory | 65,175 / 35,692 MiB |
| Already-running Ubuntu total / available memory | 31,917 / 30,638 MiB |
| Host allowance after reserve and downward rounding | 27,392 MiB |
| Guest-local allowance after host/guest bounds | 22,272 MiB |

Available memory changes over time; these numbers are observations and policy previews, not reserved allocations. The ceiling remains an exact integer and adds no physical capacity.

All **38 selections** appear: OpenClaw and Omega, each with six response engines and three learning-memory profiles (36), plus the existing Qwen and AI Training Helper Open WebUI profiles (2). Six inference and six training paths use existing capability data and resource calculations. Qwen inference is on Windows LM Studio, while its agent/tool work uses Ubuntu. Guest-local plans combine host and guest headroom. Merlin's separate browser VM remains on F: at its existing 3,072 MiB/two-vCPU configuration, and is not governed by the Viewer's huge ceiling.

Language-model context/output and training-sequence fields are distinguished from inapplicable compact-learner/solver fields. The captured Qwen inference context is 32,768 tokens; a preview maximum output does not promise that many tokens after the actual prompt and backend checks. Training mappings reuse existing paths. Qwen training still needs the separate GPU readiness check; no training readiness or learned improvement is established here. Default/male/female are memory banks, not biological brains or separate machines.

Five Lean integer-bound statements compiled with the standard `propext` dependency; Logic Theorist checked conditional implication composition. See [Formal-checks.json](../tools/vm-coordination/Formal-checks.json) and [VMResourceBounds.lean](../tools/vm-coordination/VMResourceBounds.lean). They prove the stated conditional arithmetic/logical properties, not whole-program correctness, measured hardware performance, or perpetual safety.

The archive omits raw capabilities containing model file paths, private source passages, user account information and queue records. Selected plans and source hashes remain for review. [manifest.json](../archive/2026-12-10-task015/manifest.json) identifies the published source/evidence bytes.

## Acceptance tests

- [x] 1: Exact configured ceiling, reserve, current policy and unchanged original-source hashes preserved.
- [ ] 2: Host/guest observations and route separation passed; an absolute no-start guarantee during concurrent WSL shutdown is unproved, as detailed below. No VM was resized.
- [x] 3: Catalog/view coverage of all 38 supported selections passed. This is not 38 new inference runs.
- [x] 4: Existing policy/capability bounds reused; large-setting and low-resource cases tested, effective host/guest allowances separated.
- [x] 5: Six training mappings documented, non-generative fields distinguished, no successful training or GPU-readiness claim.
- [x] 6: Bounded read-only cases and installed preservation checks passed; no submitted work or paid/provider calls in this update.
- [x] 7: Entry-point addition installed without restart; existing busy-Pause regression passed and board policy/five receipts remained unchanged.
- [x] 8: Dated guide, source and compact evidence prepared and delivered for review; actual review remains pending.

## Failures and blockers

The running-list check and telemetry probe are not atomic. An observed stopped guest is skipped, but if Ubuntu stops between the check and probe, WSL can implicitly start it. There is no explicit start/restart instruction in the reader. This edge case prevents claiming the absolute no-start acceptance condition is proved.

No fresh inference/training was run and the new GUI button was not manually clicked as part of these observations. The installed CLI and isolated UI/CLI integration tests provide narrower evidence. WSL can access host drives and is not a hostile-code sandbox. Shared hardware may still contend with games and movies.

The normal model catalogs still cannot submit or inspect the new mutual board. This existing TASK-014 gap remains: local UI/CLI/Python callers can reach the board, but direct authenticated Dot/Muse/Merlin connections and model-originated inbound board tools are not installed. Hosted providers' RAM, context limits and training are not controlled by the local resource view. The current update does not complete those broader aims.

Maren has not reviewed this batch at publication time. Prepared code, installed observation, delivered repository evidence and accepted review remain separate states.

## Next actions proposed

Maren should review this source and measured evidence, including the WSL race limitation. The existing proposed follow-up remains a narrow authenticated status/list/detail/propose tool integration for supported normal assistant catalogs, with existing authorization and no-replay tests. That follow-up is proposed, not already assigned or completed. A stronger no-start telemetry mechanism would need its own supported implementation and race test before claiming that condition.
