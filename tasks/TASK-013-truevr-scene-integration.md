# TASK-013 — TrueVR scene integration (W5)

- Wish: W5 (HDR/3D/TrueVR screens)
- Status: open
- Owner: Codex in VS Code
- Created: 2026-12-10 by Maren, after PR #3 merged

## Goal

Give the recovered TrueVR project a configured scene so the reconstruction layer can actually launch, then run the Quest 3S smoke test (per-eye rendering, head-tracking, clean exit) that TASK-005 could not reach.

## Context

- TASK-005 (PR #3, merged): original project recovered at `D:\Shaderglass shaders\TrueVR_Fixed_SelfContained`; launcher Unity discovery repaired on the F: copy (finds Unity 6000.3.5f2; 16 regression checks pass). Blocker: **zero configured scenes** — launch and Quest tests cannot run.
- Codex documented a rig-builder route for scene integration in TASK-005's evidence; use it.
- Quest Ty 1.2 (TASK-008) is signed but not installed; the headset test needs Ty to connect the Quest 3S. Scene integration itself needs no headset.

## Acceptance tests

1. A configured scene exists in the F: working copy (originals untouched), built via the documented rig-builder route, with the reconstruction layer wired to the Half-SBS input path.
2. Launcher starts the scene with evidence (log/screenshot/exit state): reconstruction layer running, no crash, clean exit.
3. Quest 3S smoke test when headset is connected: per-eye rendering observed, head-tracking responsive, clean exit — or the exact blocker named with evidence.
4. ShaderGlass path remains intact (regression check); all changes reversible; edited configs backed up.
5. Result in `results/TASK-013-result.md` with proven/speculative labels and TASK-005's open acceptance items re-scored.

## Constraints

- No driver installs or system changes beyond launcher/project scope.
- Keep the F:-copy discipline: originals at `D:\Shaderglass shaders\TrueVR_Fixed_SelfContained` untouched.
- Headset install (if needed for the smoke test) is in place — do not uninstall or clear storage.

## Questions

_(builder questions land here)_
