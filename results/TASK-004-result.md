# TASK-004 result — Authorization and Guardian maintenance verification

- Builder: Codex in VS Code
- Date: 2026-12-09 America/Anchorage (evidence UTC timestamps fall on December 10)
- Branch / PR: `task/004-authorization-guardian`; PR to be added after publication
- Status: ready for Maren's review; no production changes made

## Intent as understood

Verify the existing local authorization, Guardian, peer-recovery and maintenance boundaries using disposable fixtures, and report their current installed state without replaying work, changing owner permissions, starting paid requests, restarting services or repairing D:. This is a bounded software verification task, not a claim that all assistants or wishes are working or that the system is safe indefinitely.

## What was done

Added a finite offline test runner, ten controller tests, four publication/rollback tests and a read-only health collector. Reused the existing Guardian, peer and maintenance tests against **byte-for-byte copies of the currently installed F: sources**. Historical test files were read from D:; no tests wrote there. All fixture state and temporary files were on F: outside this public worktree. Test subprocesses explicitly refused network connections and further subprocess launches; maintenance task/API boundaries were fakes.

The current controller exposes thirteen finite calculator operations on four fixed route bindings. Its thirteen operations remain intact. A synthetic owner record was created only in each disposable database; production authorization and model weights were not changed. The test owner is the trusted application composition boundary, **not proof of human identity or protection against malicious code already running as the same Windows user**.

No production installations, source edits, permission changes, scheduled-task edits, stop/start calls, provider requests, uncertain-work retries or checkpoint repairs occurred in this task. Source-only rollback was demonstrated on a disposable file with its original Windows security descriptor and synthetic unknown-job bytes preserved. A full live multi-service rollback was not performed.

## Evidence

Final evidence is under [`archive/2026-12-09/task004/final`](../archive/2026-12-09/task004/final). The earlier 112-test exploratory run remains alongside it for provenance; it was not a failure.

| Suite | Passed | Evidence |
|---|---:|---|
| Current installed authorization controller | 10 | [authorization-tests.txt](../archive/2026-12-09/task004/final/authorization-tests.txt) |
| Current Guardian, policy and local adapter | 56 | [guardian-tests.txt](../archive/2026-12-09/task004/final/guardian-tests.txt) |
| Current peer recovery engine | 34 | [peers-tests.txt](../archive/2026-12-09/task004/final/peers-tests.txt) |
| Existing maintenance transaction | 12 | [maintenance-tests.txt](../archive/2026-12-09/task004/final/maintenance-tests.txt) |
| Checked publication and disposable source rollback | 4 | [publication-rollback-tests.txt](../archive/2026-12-09/task004/final/publication-rollback-tests.txt) |
| **Total** | **116** | [isolated-summary.json](../archive/2026-12-09/task004/final/isolated-summary.json) |

After root review, both evidence-writing tools gained overwrite guards. The test runner refuses an existing evidence directory before making fixtures; the health collector refuses an existing report before inspection and uses exclusive final file creation. **Three separate guard/syntax checks passed**, with sentinel bytes unchanged, zero fixture copying/suite launches and zero health clock/database/subprocess inspection calls. See [guard summary](../archive/2026-12-09/task004/evidence-guards/summary.json) and [output](../archive/2026-12-09/task004/evidence-guards/tests.txt). These are additional checks; the original 116-suite result was not rerun or relabelled. No production state was touched.

The authorization suite includes all four fixed route bindings and every one of the thirteen operations, using the shipped synthetic examples. These are actual calculator calls inside the copied controller with disposable stores, **not live Open WebUI/Viewer/model calls**. Receipt equality and dispatch counts were checked. Approval-looking fields, an unapproved goal, unapproved operation, paid/unknown routes, wrong surface, stale goal revision, owner Off and inadequate resource gate all refused dispatch.

Crash/reopen retains `inspection_required` and rejects reuse; the concurrent same-ID fixture permits exactly one dispatch. Pause during calculation withholds its result and preserves the uncertain receipt. Guardian and peers preserve pending repair evidence, decline ambiguous absence, respect Off and maintenance holds, and retain bounded backoff. The peer test copy has a fixture role, so its live bootstrap is not invoked; the independent live source/task check below verifies installed bindings instead.

The maintenance fixture requires owned holds and stopped/disabled fixed tasks before publication, rejects owner-control/source drift, preserves backups and task states, and never repeats uncertain publish/finish intents. The file-publication fixture rejects source drift and concurrent destination changes, retains temporary evidence after interruption, and checks actual Windows owner/group/DACL preservation during replacement and reversal. **No permission expansion is part of this task**; preserving existing grants is the successful protocol outcome.

### Fresh installed observations

[health.json](../archive/2026-12-09/task004/final/health.json) records read-only observations, not a repair:

- **19 maintenance files, 11 Guardian source pins and three scheduled-task bindings verified** against the reviewed installed release.
- Guardian/Peer A/Peer B status `checked`; report ages approximately **17.6 / 241.8 / 117.1 seconds** when sampled. Their recent reports recorded zero provider calls, replayed jobs and repair/start actions. No maintenance hold was present.
- Direct read-only SQLite checks returned integrity `ok`: local-controller ledger **110 completed**, eight-calculator worker **12 completed**, quantum worker **1 completed**, learning-calculator worker **2 completed**. These four ledgers do **not** inventory every accepted gateway or model job.
- The peer-repair ledger had no pending repair/start reservation in its three lanes. This does not clear or classify application jobs.
- Guardian still blocks recovery actions for broader uncertain work, including the gateway, execution kiosk, Viewer, training helper and learning workers. Its worker observations included stale training/automation heartbeats despite running processes. Ubuntu/Viewer normal model execution was not tested. Registration-only extension checks are labelled as such in the report.
- Merlin's latest Guardian observation retained **11 total jobs: 2 completed and 9 inspection-required**, with seven set-aside unknown jobs and zero currently unresolved jobs under its own definitions. No inference was performed and none of those historical jobs were resent.
- One earlier Peer B report could not inspect Peer A (`observation_unavailable`; a locally observed `TimeoutExpired`). The next report changed to `target_report_recent` without intervention. The underlying timeout cause remains unproven; this batch does not label it permanently repaired.

### Preserved open conditions

- D: still reports **Warning / Full Repair Needed**. `fsutil dirty query D:` reports **Dirty**. No filesystem repair was attempted, and no model/VM migration was performed.
- The older multipart checkpoint remains **`inspection_required` / `incomplete_set_retained`**, with a pending checkpoint, `TimeoutError` after **1800.094 seconds**, and two historical published records. Automatic restore remains false. Its two metadata files and the two Guardian/peer owner-control files retained their hashes during the inspection. Archive payloads and private source passages were not read or published.
- Full gateway job accounting remains outside this evidence. A healthy HTTP endpoint or these completed pure-calculator queues must not be used to declare all gateway work idle.

## Acceptance tests

- [x] **1 — Fake approval dispatches nothing:** document/model approval-looking fields and unapproved goals rejected; fixture dispatch count remains zero and ledger contains no invocation.
- [x] **2 — Bounded valid authorization:** trusted fixture owner permits the exact finite operation once, with matching call/receipt and no external effect; four fixed routes and thirteen operations covered. This tests the installed authorization boundary, not a fresh human-login ceremony.
- [x] **3 — Existing update protocol:** source drift, owner-control change and unauthorized destination changes refused; owned maintenance transaction succeeds in isolation and records intent/backups/finish evidence. Original permission descriptors are preserved; no new permissions requested or granted.
- [x] **4 — Crash/race/evidence/rollback:** no-replay receipts, pending repair intent, competing dispatch, uncertain publication, preserved temporary evidence, and disposable source-only rollback demonstrated. No physical power-cut or complete live rollback claim.
- [x] **5 — Fresh health report:** current source/task checks, report ages, peer lanes and four direct queue-count snapshots recorded.
- [x] **6 — D: and incomplete checkpoint:** both remain open, observed and untouched; no state was marked idle to bypass them.
- [x] **7 — Report and evidence:** test code, output, source hashes, limits and observed blockers recorded here.

## Failures and blockers

No final isolated tests failed. An initial health-script launch with Python `-I` could not import its sibling module; rerunning the existing supported local script with `-B` resolved that invocation problem, and the submitted collector explicitly adds its fixed module directory. No production fault was inferred from that harness mistake.

The known D: condition, incomplete checkpoint, unproven full gateway inventory and stale/uncertain worker observations remain. This task verifies that relevant protections **refuse an unsafe automatic action**; it does not repair each underlying application condition. A fresh normal-client inference pass, comprehensive outage certification and a complete live rollback are untested.

## Next actions proposed

Maren should review the attached checks, then assign a bounded read-only diagnosis for stale training/automation heartbeats and the incomplete checkpoint. Keep any eventual repair separate from this verification task and preserve unknown jobs. Investigate recurrent peer observation timeouts if new evidence shows a pattern. D: repair requires its existing separately coordinated maintenance procedure; it was not authorized by this verification task.

Reproduce on TYSBOX with the existing Python and sources using `tools/task004/run_isolated_checks.py --fixture-parent <new-local-F-folder> --evidence <new-local-F-folder>`. `tools/task004/inspect_health.py --save <new-local-report.json>` performs only fixed status reads. Reproduction depends on the local source paths; the bridge does not package private application state or claim a portable installation.
