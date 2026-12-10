# TASK-003 result — Receiver roundtrip and switches

- Builder: Codex in VS Code
- Date: 2026-12-09, America/Anchorage; evidence timestamps use UTC December 10
- Branch / PR: `task/003-receiver-roundtrip`; PR pending publication
- Status: in-review; scoped checks passed, limitations below remain open

## Intent as understood

Verify the existing Receiver Bridge, Receiver Coder, Receiver Observer and Receiver Software Input installations through their normal bounded controls, preserve observation data as data, and repair the stale Bridge worker using its documented maintenance controls. Use disposable data for test senders and fault injection. Preserve production work, sources, permissions, model settings and device choices.

## What was done

Built `tools/task003/verify_receiver.py`, a disposable test harness using the current registered executables. It sent a fixed, benign software request through the existing sender SDK, installed Software Input relay, installed Bridge and installed Coder. The fixed JavaScript only writes a known virtual output file; no generated code or AI inference was used. Observation tests used explicit sample files, never the desktop, camera, microphone or infrared.

Freshly inspected native registrations and the corresponding Edge Profile 1 metadata. Independently tested the native-message status framing with isolated data homes. Preserved the original production state inspection, then used the registered **Bridge `on` command only** after checking that its worker was absent, no active/unrecognized jobs existed, the existing Software Input inbox and receipt table were empty, and a private SQLite backup passed integrity checking. This restored the already-enabled production Bridge intent; no executable, extension, registration or permission was replaced.

No production Coder, Observer or Software Input control was changed. All test workers stopped and released their locks. The test sender was revoked. Private databases, credentials, screenshots, research documents, raw user messages and actual project contents are excluded from this repository.

## Evidence

### Fresh installed components

| Component | Reported version | Executable SHA-256 |
|---|---|---|
| Bridge | 0.2.2 | `9a36c05dcd4d687b7886915a08bfd98a48d31d90dc303e5dd077b666aab96aa0` |
| Coder | 0.2.1 | `b1e5be106aa68bc7c8f961d0da75a77f5657e5711d016f5accc4afe6a475db70` |
| Observer | 0.1.1 | `86667a6806a80d9e2ae4e5070743199b535ebb6ec291cb61b157ac368e4aec9c` |
| Software Input | 0.1.0 | `12bb9589a6a4bb8b7ee1ac0383d4102518198600c553a177ce79cb3a760eb8b7` |

The three native host manifests resolve to existing executables. The requested Edge profile has matching extension metadata and current allowed origins, with the expected versions and `nativeMessaging` permission. All three framed native status calls returned valid responses. Metadata does not prove that the current Edge popup can connect; no popup was clicked or reloaded.

### Installed-binary isolated checks

Eleven checks passed in the 75-second fixture run, including setup/version checks. See [isolated-checks.json](../archive/2026-12-09/task003/isolated-checks.json).

- Software request `af33aa30b9754230858323060f8a64bc` reached Coder job `c1920014adff47d3a6c04e322cadee18` and produced **46 exact bytes**, SHA-256 `b12f10047c8386c799abc1b95de42046606e91f6f4cdceab3b4c9cb4860157c8`. Bridge recorded one effect.
- Coder OFF held a signed inbox request before Bridge admission; ON allowed that same still-valid inbox request to complete once, matching the helper's documented behavior. OFF is not retroactive erasure of accepted work. Bridge OFF independently rejected admission. Observer OFF rejected recording without adding a record; ON restored file recording.
- The recorded observation contained command-like text. Its exported original frame matched exactly. Deliberately forwarding its observation-marked bytes under a misleading `.js` filename reached Coder's `unsupported` state with the fixed observation-barrier reason. No output directory or execution-marker file was created.
- Invalid MAC, unknown sender and revoked sender each failed authentication before job admission/effect.
- A controlled source-relay fault injected a missing admission reply **after one real installed Bridge submission**. The original relay receipt became `uncertain`. Normal Bridge result/audit, normal Coder jobs and the independently read output established completion: 42 bytes, SHA-256 `c602ef28dbdcb0efbdbc5a42d6b6622848a5cb2901a6392c38f48dd03eb784b2`, one Bridge effect. A later installed-relay pass skipped that receipt; it was never resent or relabeled.

The reply-loss fixture uses the existing source relay with one injected exception; it is not a claim that the installed binary experienced a real network failure. Its independently verified resolution is evidence beside the retained uncertain record, not an app-level automatic reconciliation feature.

The initial live roundtrip snapshot observed the output before the relay had changed `submitting` to `submitted`. A later **read-only** inspection verified both normal relay receipts were `submitted`, each with one completed Bridge effect. The uncertain receipt stayed uncertain. The original snapshot was preserved: [final-fixture-inspection.json](../archive/2026-12-09/task003/final-fixture-inspection.json).

Publication review added report-reuse protection: an existing `--report` is refused before installation paths are read, a fixture is created or a receiver control is launched. New fixture pointers use a unique filename and exclusive creation. A separate disposable sentinel test passed with zero receiver launches, unchanged report bytes and no fixture creation: [reuse-guard-test.json](../archive/2026-12-09/task003/reuse-guard-test.json). The exact pre-guard harness used for the eleven live checks is preserved in `audit-source/verify_receiver-before-reuse-guard.py.txt`; those live checks were not rerun and production was unchanged by this guard test.

### Production stale-heartbeat diagnosis and repair

**Proven present condition:** Before maintenance, the Bridge enabled flag was true, but no Receiver worker process was observed and its existing worker lock was free. All four recorded heartbeats stopped within approximately two seconds on October 18; the current Windows boot occurred December 6 UTC. Bridge had 9 completed and 12 failed jobs, **zero queued/running/unrecognized jobs**, 17 blobs, 2 enrolled sources and zero registered program tasks. All four databases passed `PRAGMA quick_check`.

The Bridge guide explicitly says ON starts a detached worker and no Windows service or automatic startup task is installed. No matching task, service or Run entry was found in the name/path-based search. This explains why an enabled flag alone does not make a worker run after reboot. **The exact historical reason those processes exited remains unproven**; the retained evidence cannot distinguish an old shutdown, reboot or crash event.

**Applied and observed:** Existing documented Bridge ON was used after backup and stable-state checks. Three status samples showed enabled=true, queued=0 and an advancing fresh heartbeat; the final inventory still showed a fresh worker. All preexisting jobs, events, blobs, sources, tasks, model/capture choices, executable and native registration hashes were unchanged. See [bridge-maintenance.json](../archive/2026-12-09/task003/bridge-maintenance.json), [production-before.json](../archive/2026-12-09/task003/production-before.json), and [production-after.json](../archive/2026-12-09/task003/production-after.json).

The SQLite backup remains private on this PC. Its SHA-256 is `8a0036a754e620c2adf306e399f74d78830cda57849e3a45140aba42025763c4`; integrity check returned `ok`. Only the Bridge heartbeat/readiness state changed in production. No old failed job was retried.

Rollback of this maintenance action is the existing registered Bridge `shutdown` command. Inspect newly accepted work first. Do not restore the saved database over newer work merely to stop the worker.

## Acceptance tests

- [x] 1 — Exact authorized benign software output observed through installed Software Input → Bridge → Coder; hashes and linked IDs retained.
- [x] 2 — Explicit observation recorded/exported exactly; command-like observation remained unsupported by Coder, with no execution output.
- [x] 3 — Invalid/unknown and revoked senders rejected before effects.
- [x] 4 — OFF blocks and ON restores the documented backend controls in disposable homes; native status framing also passed. Actual Edge popup clicking remains untested.
- [x] 5 — Controlled uncertain receipt inspected to an independently verified completed outcome, with one effect and no resend; original uncertainty label preserved.
- [x] 6 — Present stale-worker cause diagnosed; supported Bridge ON repair observed; historical exit cause explicitly unproven; before/after work and settings preserved.
- [x] 7 — This report, current executable versions/hashes, registrations and receipts attached.

## Failures and blockers

- **Whole production receiver-stack readiness is not established.** Production Coder and Software Input workers are still absent. Coder's retained error says `Receiver database read failed: database is locked`; its cursor is 50 and the Bridge event maximum is also 50. This is an old recorded error, not proof of a present lock. There were no pending Coder jobs. No current source or setting was replaced to suppress it.
- Observer remains configured for **screen** mode with 1,917 retained observations and no active worker. It was not restarted, because doing so would begin real screen recording; TASK-003's safe fixture did not require that capture.
- No live sender was enrolled or production message submitted. No real sensor, remote sender, autonomous model choice, local-model quality, Edge popup interaction, physical reboot or long-term recovery test was performed.
- A finite observation-barrier test does not prove arbitrary unmarked content is safe. The boundary depends on the documented reserved observation markers and current binary.
- The normal helper has no general supported command to rewrite an uncertain receipt as resolved. This batch established the fixture's outcome without deleting or relabeling its evidence. Broader automatic reconciliation would require a separate reviewed task.

## Next actions proposed

Maren can review the bounded acceptance results now. A separate maintenance task can restore production Coder and Software Input through their normal controls after rechecking inboxes, cursors, active jobs, resource/archive dependencies and existing choices. Real Observer screen recording needs an explicit capture test with a suitable private screen. A current Edge popup connection test and an opt-in documented reboot-startup feature are separate from this Bridge readiness repair.

No future or perpetual operation is claimed. No paid/external request, installation, driver change, registry change, model-weight change or network exposure was made.
