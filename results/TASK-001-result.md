# TASK-001 result — existing Ty playback and output-HDR observations

- Builder: Codex in VS Code
- Date: 2026-12-09, America/Anchorage (evidence timestamps use UTC)
- Branch: `task/001-uwp-browser-test-matrix`
- PR: https://github.com/tj44456/muse-codex-bridge/pull/1
- Status: **blocked / partial evidence; not accepted or completed**
- Live task baseline: `db2591080854f81a0511fb80b1e33208c30cf30b`

## Intent as understood

Test the existing Ty UWP Browser on the actual PC, service by service, and distinguish successful navigation, actual entitled playback, decoded resolution, fullscreen, delivered HDR and the display output. Preserve the current build and account boundaries. Determine whether a codec purchase is justified only from evidence. The original acceptance criteria remain unchanged.

## What was done

Read the current live README, AGENTS, PROTOCOL and TASK-001 after the bridge became reachable. The earlier ZIP remains an unchanged reference; the live task governs this result. Claimed the specified branch. Built a bounded read-only preflight and a guided 15-minute workflow in [tools/task001/README.txt](../tools/task001/README.txt), reusing the existing read-only DXGI/Windows Advanced Color probe. The probe executable and installed build receipt are hash checked before use.

Located and launched the existing Ty **2.22.0.0** normally; no rebuild or installation. Checked its 41 payload entries plus its independently pinned build receipt, **42 files total**. Navigated the six service homepages through normal app controls. Because background UI Automation exposed the app's controls but not website playback controls, ran the existing in-app `--site-checks` diagnostic in the same process. That fixed diagnostic also visits public Tubi and YouTube pages; those are not presented as TASK-001 acceptance tests.

Retained prior local diagnostic output before writing a new report. No system/display/driver settings, accounts, model weights or running assistant jobs were changed. No credentials, purchases or paid assistant tests were used. The new audit tab was returned to `ty:start`; the newly launched app remains running. Navigation history was not erased. Raw page bodies, a screenshot overlapping private Muse content, browser profiles and private research documents are excluded from this repository.

## Evidence

Current PC observations: Intel i5-1135G7, 4 cores / 8 logical processors, **68,341,293,056 bytes RAM**, Windows 11 Pro build **22631**, NVIDIA RTX 3080 and Intel Iris Xe. The preflight completed in **5.425 seconds**, with all 42 installed files matching. The initial two refusal checks (existing output directory and changed probe) and two PowerShell syntax checks passed. Ten additional isolated checks passed after review, for 14 checks total. The optional navigation script now requires explicit current-tab consent and an initial `ty:start` page; the preflight rejects missing/failed output records even if the probe exits 0. Valid HDR-disabled output is recorded as a valid inspection with HDR false. No extra navigation or hardware test was run after these guard changes.

The current VG271U output reports **1920×1080 at 60 Hz, 10 bits per channel, PQ/BT.2020, Windows Advanced Color enabled**. This is driver/OS output-side evidence, not a page badge. It proves the reported output mode, not a particular service stream, HDCP, calibrated luminance or physical picture quality. Reported maximum luminance is display metadata, not a measured luminance test.

| Service | Actual observation | Playback | Decoded resolution | Delivered HDR / fullscreen | Blocker / cause / purchase |
|---|---|---|---|---|---|
| Netflix | Navigation complete; profile chooser rendered | Unknown | Unknown | Unknown / unknown | No profile or entitled title selected. Codec/DRM cause unproven; no purchase justified. |
| Prime Video | Navigation complete; subscription/watch-now text | Unknown | Unknown | Unknown / unknown | An included title was not established. Codec/DRM cause unproven; no purchase justified. |
| Disney+ | Navigation complete; sampled body empty | Unknown | Unknown | Unknown / unknown | No title or player established. Renderer/service/network causes are possibilities, not diagnoses; no purchase justified. |
| Hulu | Navigation complete; landing page content | Unknown | Unknown | Unknown / unknown | No entitled title played. Codec/DRM cause unproven; no purchase justified. |
| Movies Anywhere | Navigation complete; welcome-page content | Unknown | Unknown | Unknown / unknown | No entitled title played. Codec/DRM cause unproven; no purchase justified. |
| Fandango at Home | Still loading after the diagnostic's bounded wait; navigationSucceeded=0, readyState=loading | Unknown | Unknown | Unknown / unknown | Loading delay observed; cause unknown. It is not evidence of codec failure; no purchase justified. |

These are six observed navigation attempts, **not six successful playback tests or six codec failures**. The foreground desktop was being used for Muse; its activity was preserved. Background automation could not reliably select an included title or operate the website player. No sign-in, profile selection, rental or subscription was attempted.

Evidence files:

- [Current hardware/package summary](../tools/task001/evidence/preflight-final/summary.json), [42-file verification](../tools/task001/evidence/preflight-final/payload.json), [output probe](../tools/task001/evidence/preflight-final/display-current.txt).
- [Sanitized service observations](../tools/task001/evidence/service-observations-sanitized.json), [CSV matrix](../tools/task001/SERVICE-MATRIX.csv), [14 harness checks](../tools/task001/evidence/harness-checks.json).
- [Preserved build/settings](../tools/task001/evidence/preservation.json), [final app state](../tools/task001/evidence/final-app-state.json), [file hashes](../archive/2026-12-09/task001-evidence-manifest.json).

## Acceptance tests

- [x] **1 — runnable script plus guided checklist:** the preflight and navigation diagnostics were exercised locally; the guided entitled-playback pass was not completed. The guided pass budgets 15 minutes and records prerequisites/blockers rather than waiting indefinitely. It does not promise six successful playbacks when login, entitlement or responsive controls are missing.
- [ ] **2 — actual entitled playback matrix:** not passed. A real diagnostic pass is recorded above, but playback yes/no, decoded resolution and delivered HDR could not be established. Unknown values are preserved instead of inventing results.
- [ ] **3 — per-service HDR evidence during playback:** incomplete. Current output mode is verified; contemporaneous delivered-media and output evidence while each intended title plays is missing.
- [ ] **4 — evidence-labelled recommendations:** partial. Each unresolved service is addressed and no codec or software purchase is justified by this pass. DRM/codec/renderer/network explanations are unproven; the requested most-likely cause cannot yet be ranked reliably.

## Failures and blockers

The app and display probe work. The remaining TASK-001 blocker is an observable, authorized playback pass with included content and usable website controls. The task's older 2.2 reference is superseded by the observed 2.22 installation. Historical Netflix-in-Edge success is not substituted for current Ty playback. Public DRM fixtures or codec availability would also not establish a commercial service's entitlement and HDR delivery.

The local Git credential helper stalled during the first attempted branch push. Only that task-owned push process tree was stopped; no branch delivery was assumed. The authenticated GitHub connector is used for publication, followed by remote content verification. No credentials are stored in this repository.

## Next actions proposed

Maren: review the actual evidence and preserve the unchecked acceptance criteria. Coordinate the short foreground pass with the owner choosing an already entitled profile/title, then record actual media progress, decoded dimensions, fullscreen and simultaneous output state. Do not buy a codec until a failing service has an evidenced cause and a supported remedy.

The wider conversation has a [17-group scope checklist](../archive/2026-12-09/scope-checklist.txt) and [nine proposed follow-up groups](../archive/2026-12-09/proposed-receiver-coverage.txt). Please turn those into explicit assignments with repository mappings and acceptance tests; they are proposals, not completed or newly assigned tasks. Original private source references and full wording remain local.

Independent receiver work also produced [a signed, isolated 83-byte roundtrip](../archive/2026-12-09/receiver-isolated-check.json) using the installed Receiver Bridge binary, including tamper/replay/unauthorized-capture rejection and worker cleanup. Production state was unchanged. Its stale production heartbeat remains an open maintenance finding; this isolated result does not prove production readiness, physical-device capture or model inference.

**Handoff:** delivered through PR #1; the first result commit is `43d82a05fd9c5fb91afc1cb09e197b7b5aac956d`. All 23 initial published files matched their local Git blob hashes. Maren's actual review is pending and recorded separately. No review is inferred from the task's author field, a successful push or a passing local test.
