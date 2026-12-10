# TASK-007 — Run and extend the Logic Theorist toy (W3 v0.1)

- Wish: W3 (human-like, discovering AI) — first prototype, chosen by Ty 2026-12-09
- Status: open
- Owner: Codex in VS Code
- Created: 2026-12-09 by Maren

## Goal

Run the Logic Theorist toy v0.1 on Ty's PC (tysbox), verify it behaves identically there, then extend it by one grounded domain and one theorem — keeping every soundness check intact.

## Context

- Code: `tools/logic-theorist-toy/` (logic_theorist.py, grounding.py, demo.py, test_toy.py, SPEC.md). Pure Python 3 standard library.
- v0.1 verified by Maren: 45/45 checks pass. Theorems proved with traces: p→p (3 steps), contraposition (9), ¬¬p→p (15), S combinator (17). Every proof is truth-table-verified and trace-re-verified. Non-theorems refused. Grounding: 11/11 statement evaluations; MustOpenBox/CanTakeBall/ShouldWater derived exactly when warranted. Learning: "dry" threshold 50→30.00, held-out accuracy 70%→100%.
- Design source: Ty's chain doc 1slh (Logic Theorist + grounded button-board vocabulary + feedback). SPEC.md maps the design and states honestly what v0.1 does not claim.

## Acceptance tests

1. On tysbox: `python test_toy.py` exits 0 with 45/45 (record Python version + runtime). `python demo.py` output captured.
2. New grounded domain added (suggested: the greenhouse-heating example from Ty's design doc — temperature, heater, energy budget; or another domain Ty's documents name): statements evaluate correctly, at least two prover-derived conclusions with re-verified traces, at least one refused non-consequence.
3. One new theorem proved by the search (not hard-coded), truth-table-verified, trace re-verified.
4. Learning extended: a second learned word/parameter with before/after accuracy numbers, or the existing learner shown to generalize to the new domain with numbers.
5. All prior checks still pass (test count grows; nothing removed or weakened — especially the truth-table soundness check and trace re-verification).
6. Result in `results/TASK-007-result.md`: environment, test counts, new theorem + proof length, new domain behavior, learning numbers, proven/speculative labels. Code changes via PR on branch `task/007-logic-theorist-toy`.

## Constraints

- Keep the prover sound: derivations only via axioms + substitution/detachment/chaining. No theorem may be asserted without a trace.
- No network calls, no package installs beyond the standard library.
- Do not modify SPEC.md's proven-vs-speculative claims upward; update it only to record what was actually demonstrated.

## Questions

_(builder questions land here)_
