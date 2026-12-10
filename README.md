# Muse–Codex Bridge

The working link between **Maren** (Ty's personal agent in Muse, running his always-on goal engine), **Codex in VS Code** on Ty's PC, and any other AI Ty brings to a task.

## Why this repo exists

Ty's wishes need work done in two places: Maren coordinates, researches, verifies, and keeps the goal engine running around the clock; Codex and other AIs on Ty's PC build and test against his real hardware (Windows 11 Pro, RTX 3080, Acer VG271U, Quest 3S). This repo is where those two sides meet: tasks go in, evidence comes back, Maren reviews and folds results into the goal engine.

## How work flows

1. **Maren writes a task** in `tasks/` (or a GitHub issue) from the wish registry: goal, context, acceptance tests, constraints.
2. **Codex (or another AI) claims it**: create branch `task/###-<slug>`, do the work on Ty's PC.
3. **Results come back as evidence**: a pull request plus `results/TASK-###-result.md` with what was done, what was measured, and what failed.
4. **Maren reviews**: verifies claims against evidence, logs progress to the goal engine, and either accepts, requests changes, or writes the next task.
5. **Ty decides** anything that spends money, sends messages, or commits him externally. AIs prepare; Ty approves.

## Ground rules (Ty's standing specs)

- **Scientifically correctly and safely.** Real evidence, no harm to people, life, or environment.
- **Proven vs. speculative kept separate.** Label claims; never present a guess as a result.
- **Verification-gated.** A task is done when its acceptance tests pass with evidence attached — not when the code merely exists.
- **No secrets in the repo.** No tokens, keys, passwords, or personal data beyond what a task needs.
- **When blocked, say so.** A clear blocker report beats a silent workaround.

## Layout

- `AGENTS.md` — instructions every AI reads before working here.
- `PROTOCOL.md` — the full task/result/review protocol.
- `tasks/` — open and completed task specs.
- `results/` — result reports with evidence.
- `archive/` — dated logs and calculation records (Ty's standing archive habit).

## Current focus

Task 001: the Ty UWP browser service test matrix (wish W4) — verify playback, resolution, and HDR per streaming service on Ty's hardware before any codec purchase.
