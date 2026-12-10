# Logic Theorist Toy v0.1 — Specification

**Date:** 2026-12-09
**Wish:** W3 (a human-like, discovering AI) — first prototype, chosen by Ty
**Design source:** Ty's chain document (Drive 1slh): a Logic Theorist-style
logical thinking mechanism combined with grounded words that develop meaning
through feedback, inside a control loop that keeps conclusions checked.

## Purpose

A small, runnable, tested prototype that combines two ideas from the chain
design:

1. **Logic checks deductions.** A theorem prover in the style of Newell,
   Shaw & Simon's Logic Theorist (1956) derives theorems of propositional
   logic from the Principia Mathematica axioms, producing a step-by-step
   proof trace where every step names its justification.
2. **Words are grounded, and feedback develops meaning.** A "button board"
   vocabulary is bound to a tiny simulated world (a ball, a box, a plant,
   soil with a numeric moisture level). Statements like "ball inside box"
   and "soil dry" are evaluated against the world; facts and rules are
   encoded as propositional formulas and the prover derives conclusions
   ("must open the box", "should water"). The word "dry" starts with a
   wrong moisture threshold and is corrected by feedback until its meaning
   matches the world.

Together they run the chain's loop: **interpret → propose → calculate →
check → act → observe → revise**.

## How it maps to the chain design (Drive 1slh)

| Chain design element | v0.1 realization |
|---|---|
| Logic Theorist as a reasoning tool that checks deductions | `logic_theorist.py`: Principia axioms + substitution, detachment, chaining; every proof step justified and re-verifiable |
| Words bound to experiences (dog-button analogy) | `grounding.py` ButtonBoard: concepts bound to world objects, properties, and relations (inside, open, dry) |
| Combinations express new things | Composed statements ("ball inside box", "soil dry") evaluated against world state; facts+rules compose into derivations |
| Feedback develops meaning | `DryLearner`: predictions checked against outcomes; the "dry" threshold is bracket-corrected from feedback |
| Interpret → propose → calculate → check → act → observe → revise | `demo.py` scenarios A and B run the full loop with a readable trace |
| Controls outside the thinking model; independent verification | Conclusions only via sound rules; tests re-verify every trace step and check theorems against an independent truth-table oracle |
| Male/female models on a shared foundation | Not in v0.1 (see Next iterations); the architecture is a single shared foundation by construction |

## Architecture

- **`logic_theorist.py`** — Formula AST (`Var`, `Not`, `Or`; implication
  `A → B` is `Or(Not(A), B)` as in Principia, displayed with →). Parser for
  strings like `(p -> q) -> (~q -> ~p)`; pretty-printer. Axioms A1–A5
  (Principia *1.2–*1.6). Search: LT-style heuristics — matching against
  axiom instances, detachment attempts, syllogism chaining — implemented as
  bounded saturation over axiom instances, smallest-formula-first, with
  chaining restricted to goal vocabulary. Previously proved theorems
  (identity, double-negation introduction, contraposition, excluded
  middle, double-negation elimination, transitivity, exchange) are reused
  as lemma schemas, as Logic Theorist reused its theorems; lemma uses are
  expanded back to axiom-level steps in returned traces. `prove_from`
  derives conclusions from premises by detachment/chaining only.
  `is_tautology` is an independent truth-table checker (test oracle, not
  part of search).
- **`grounding.py`** — `World` (ball location, box open/closed, soil
  moisture, plant needs/wilts), `ButtonBoard.evaluate`, propositional
  encoding (`facts_from_world`, `RULES`), `derive` (prover-backed
  conclusions), `DryLearner` (bracket learning), `run_learning_experiment`.
- **`demo.py`** — Two end-to-end scenarios plus learning summary and a
  theorem-proving showcase.
- **`test_toy.py`** — 45 checks: parser round-trips and rejections;
  required theorems proved, truth-table-verified, traces re-verified rule
  by rule; non-theorems refused; grounding battery (11 cases); derived
  conclusions match expectations and non-conclusions are refused;
  learning accuracy measured before/after; demo runs clean.

## How to run

```sh
python3 logic_theorist.py   # proves the four showcase theorems, prints traces
python3 grounding.py        # world facts, a derivation, learning experiment
python3 demo.py             # full readable demo (scenarios A and B)
python3 test_toy.py         # test suite; exits nonzero on any failure
```

Python 3 standard library only; no network. The full test suite takes
under a minute (most of it is the S-combinator proof search).

## Results (2026-12-09)

- **Theorems proved** (all verified as tautologies by truth table; all
  traces re-verified step by step):
  - `p → p` — 3 steps
  - `(p → q) → (¬q → ¬p)` (contraposition) — 9 steps
  - `¬¬p → p` (double-negation elimination) — 15 steps
  - `(p → (q → r)) → ((p → q) → (p → r))` (S combinator) — 17 steps
- **No theorem substitutions were needed**: all four required theorems are
  proved by the bounded search as specified.
- **Soundness guards**: `p → q`, `p ∨ q`, `¬p → p` are correctly not proved.
- **Learning**: "dry" threshold 50.0 → 30.00 (true boundary 30);
  held-out accuracy 70% → 100% (10 scenarios).
- **Grounding**: 11/11 statement evaluations match world state;
  `MustOpenBox`, `CanTakeBall`, `ShouldWater` derived exactly when they
  should be, and refused otherwise.
- **Tests**: 45/45 passed. Full outputs in `RUN-REPORT-2026-12-09.txt`.

## Proven vs. speculative (honest scope)

**What v0.1 demonstrates (proven, by the tests above):**

- Sound theorem proving for a useful fragment of propositional logic:
  every proved theorem is a truth-table tautology, and every proof step
  follows from the axioms by substitution, detachment, or chaining.
- Grounded statement evaluation: button-board statements track a changing
  world state correctly, and prover-derived conclusions match the world's
  rules (including correctly *refusing* conclusions that do not follow).
- Feedback learning of a word's meaning: one threshold parameter,
  corrected by observed outcomes, measurably improves prediction accuracy
  on held-out scenarios (70% → 100%).
- The full interpret→…→revise loop runs end-to-end in two scenarios.

**What v0.1 does not demonstrate (speculative / not claimed):**

- No general understanding. The prover handles propositional logic only —
  no quantifiers, no arithmetic, no open-ended language. The vocabulary is
  eight fixed statements over a three-object world.
- The "learning" is one numeric threshold corrected by a bracketing rule,
  not concept formation, memory, or brain-like learning. It shows the
  feedback mechanism in miniature, nothing more.
- Nothing here is evidence about human-like intelligence, consciousness, or
  the BERT pair specification. The 30,000–50,000× intelligence figures in
  the chain remain speculative with no present metric (see the wish
  registry's feasibility notes).
- The prover's search is bounded and heuristic; harder theorems may need
  larger bounds or better heuristics. Soundness does not depend on the
  bounds — only completeness does.

## Next iterations

1. **Richer logic**: add conjunction/disjunction reasoning patterns and a
   small first-order layer (objects, relations like `inside(x, y)` with
   variables) so rules quantify over the world instead of naming atoms.
2. **Growing vocabulary**: new buttons learned from experience — propose a
   word for a recurring percept pattern, test it by prediction, keep or
   revise it (the chain's "button board grows into expressions").
3. **Memory**: persistent episodic memory of scenarios and outcomes;
   conclusions checked against remembered cases, not only current rules.
4. **Predictive model**: learn simple world dynamics (watering raises
   moisture by ~45) and plan with predicted outcomes before acting.
5. **AlphaZero-style practice**: self-play/practice loop on a small task
   (the chain's AlphaZero seed) feeding the same check/act loop.
6. **Male/female pair on a shared foundation**: two instances sharing the
   architecture, differing only in measured parameters, per the chain's
   evidence-based framing.
7. **Bridge integration**: run the toy on tysbox via the muse-codex-bridge
   (TASK-007 candidate) so Codex can extend and test it on Ty's PC.
