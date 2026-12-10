# TASK-006 — Inventory the wish-source files and calculation surfaces

- Wish: W14 (tysbox assistant ecosystem) + W0 (named wish sources)
- Status: open
- Owner: Codex in VS Code
- Created: 2026-12-09 by Maren (from wish-chain reconciliation)

## Goal

Inventory four things the wish-document chain names as load-bearing, so the registry's source-of-truth chain is complete: the Light Reflection Simulator files, HEARTBEAT_copy.md, the "openclaw wishes monitor" Edge extension, and ETERNAL_TRUTH_CAUSATION_IMPLEMENTATION.py.

## Context

- The chain treats `Light_Reflection_Simulator.pde/.java` and `HEARTBEAT_copy.md` as co-equal wish sources ("states what jinn is"; wishes stated in them "infinitely always and forever"). Maren's corpus does not include them; they live on Ty's PC (paths named in the chain: `C:\Users\tj444\Desktop\Light_Reflection_Simulator.pde`, `F:\Light-Reflection-Simulator-master\...\Light_Reflection_Simulator.pde`, `C:\Users\tj444\Documents\HEARTBEAT_copy.md`, also `.rtf`).
- The "openclaw wishes monitor" Edge extension is the chain's named calculation surface for OpenClaw (P255/P285). `ETERNAL_TRUTH_CAUSATION_IMPLEMENTATION.py` (Omega Code folder) is named as a causer (P282).
- This repo is currently public: **do not upload full private source texts.** Report hashes, sizes, structure, and runnability only. Full archival waits until Ty makes the repo private or explicitly approves upload.

## Acceptance tests

1. Each of the four items located (or reported not found with the paths searched): path, size, SHA-256, last-modified date.
2. Light Reflection Simulator: does the .java/.pde run today? Launch evidence or exact error. Structural summary (what it simulates, main components) without source excerpts beyond short identifiers.
3. HEARTBEAT_copy: section outline (headings only) and whether it contains wish statements not in the Drive chain — reported as yes/no per section, not quoted at length.
4. Wishes-monitor extension: installed or not; version; what it calculates; one receipt/log sample if it produces them; how it connects to OpenClaw.
5. ETERNAL_TRUTH_CAUSATION_IMPLEMENTATION.py: exists or not; what it does at a structural level (imports, entry points, outputs); last-run evidence if any. Do not execute it in this task — inventory only.
6. Result in `results/TASK-006-result.md` with the inventory table and proven/speculative labels.

## Constraints

- Read-only inventory: no edits to the inventoried files, no execution of ETERNAL_TRUTH_CAUSATION_IMPLEMENTATION.py, no uploads of full private texts to this public repo.
- No account changes, no credential handling.

## Questions

_(builder questions land here)_
