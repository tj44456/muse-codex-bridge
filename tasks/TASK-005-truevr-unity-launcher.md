# TASK-005 — TrueVR Unity launcher path fix

- Wish: W5 (HDR/3D/TrueVR screens — everything in true VR)
- Status: open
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

_(builder questions land here)_
