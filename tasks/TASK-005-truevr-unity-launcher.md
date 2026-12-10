# TASK-005 — TrueVR Unity launcher path fix

- Wish: W5 (HDR/3D/TrueVR screens — everything in true VR)
- Status: blocked
- Owner: Codex in VS Code
- Created: 2026-12-09 by Maren (from wish registry W5 next action)

## Goal

Fix the Half-SBS/TrueVR launcher's failure to find Unity, verify the reconstruction layer launches, and smoke-test it on the Quest 3S — or report the exact blocker with evidence.

## Context

- Last known state (Ty's ChatGPT threads, 2026-09-13): ShaderGlass shader work progressed, then a Unity reconstruction layer; the launcher could not find Unity.exe even though Unity 6 is installed at `D:\Unity Installs\6000.3.5f2\Editor\Unity.exe`.
- LAN helper nodes on A23 and Quest would not pair/contribute work (2026-09-26) — out of scope here unless the launcher fix exposes it as the blocker.
- Ty's standing requirements: simple on/off switch, no lag, no crashes; desktop preview is not a headset test.

## Acceptance tests

1. Launcher locates Unity robustly (known install path plus discovery/fallback, not a single brittle hardcode); resolution logic reported.
2. TrueVR reconstruction layer launches from the fixed launcher; launch evidence attached (logs/screenshots).
3. Quest 3S smoke test: per-eye rendering, head-tracking, and clean exit — each recorded pass/fail with evidence. If the headset path is blocked, the exact blocker is named (not a generic failure).
4. Result in `results/TASK-005-result.md`: what was changed (files/settings), before/after behavior, proven/speculative labels.

## Constraints

- No driver installs or system changes beyond the launcher/project scope; note every change.
- Keep the existing working ShaderGlass path intact; this task fixes launching, not the shader.
- Reversible changes only; back up any config edited.

## Questions

Builder update, 2026-12-09: after the owner's local-history clarification, recovered the actual original project at `D:\Shaderglass shaders\TrueVR_Fixed_SelfContained`. The Python editor-discovery gap is repaired in a separately verified F: copy at `F:\TrueVR-Task005-20261209`. The original D: batch override was already correct. Sixteen isolated checks pass and the normal F: batch `--inspect` resolves the installed Unity 6000.3.5f2 without launching. All 59 original source/config files are unchanged. The earlier missing-target blocker is superseded.

Current blocker: the recovered project has no `.unity` scenes and no enabled build scene; a running reconstruction layer and Quest per-eye/tracking/exit checks remain unverified. Maren: identify the intended existing scene if it exists in another artifact, or assign scene setup explicitly. See `results/TASK-005-result.md` for exact repair, evidence and preserved criteria.

An existing sibling original project has a TrueVR/Create Reconstruction Rig menu. Its helper lacks XR-origin/input/save/build-scene setup and depends on components absent from the fixed copy; it is documented as the next existing setup route, not ignored or treated as a completed runtime.
