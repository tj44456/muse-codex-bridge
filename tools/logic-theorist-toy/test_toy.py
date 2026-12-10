"""Tests for the Logic Theorist toy.

Run: python3 test_toy.py
Exits 0 if all tests pass, 1 otherwise. Prints a pass/fail summary.

What is checked:
  1. Parser/printer round-trips and error handling.
  2. Soundness: every theorem the prover proves is verified as a
     tautology by an independent truth-table checker.
  3. The required theorems are proved, each with a proof trace whose
     steps are re-verified rule by rule.
  4. Grounding: statement evaluation matches world state across a
     battery of cases; prover-derived conclusions match expectations;
     conclusions that should NOT follow are not derived.
  5. Learning: measured accuracy after feedback exceeds accuracy before.
  6. The demo runs end-to-end without error.
"""

import subprocess
import sys

from logic_theorist import (
    AXIOMS,
    Implies,
    Not,
    Or,
    Var,
    as_implication,
    is_tautology,
    match,
    parse,
    prove,
    prove_from,
    show,
    substitute,
)
from grounding import (
    ButtonBoard,
    DryLearner,
    World,
    derive,
    make_scenarios,
    run_learning_experiment,
)

RESULTS = []


def check(name, condition, detail=""):
    RESULTS.append((name, bool(condition), detail))
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {name}" + (f" -- {detail}" if detail else ""))


# ---------------------------------------------------------------------------
# 1. Parser / printer
# ---------------------------------------------------------------------------

def test_parser():
    samples = [
        "p",
        "~p",
        "p v q",
        "p -> q",
        "(p -> q) -> (~q -> ~p)",
        "~~p -> p",
        "(p -> (q -> r)) -> ((p -> q) -> (p -> r))",
        "BallInBox -> (~BoxOpen -> MustOpenBox)",
    ]
    ok = True
    for s in samples:
        f = parse(s)
        if parse(show(f).replace("→", "->").replace("∨", "v").replace("¬", "~")) != f:
            ok = False
            print(f"    round-trip mismatch for {s!r}: printed {show(f)!r}")
    check("parser/printer round-trip", ok)

    check("implication is Or(Not(a), b)",
          parse("p -> q") == Or(Not(Var("p")), Var("q")))
    check("implication displays with arrow", "→" in show(parse("p -> q")))

    for bad in ["", "p ->", "(p", "p q", "-> p"]:
        try:
            parse(bad)
            check(f"parser rejects {bad!r}", False, "no error raised")
        except Exception:
            check(f"parser rejects {bad!r}", True)


# ---------------------------------------------------------------------------
# 2/3. Theorems: proved, sound, traces re-verified
# ---------------------------------------------------------------------------

REQUIRED_THEOREMS = [
    "p -> p",
    "(p -> q) -> (~q -> ~p)",
    "~~p -> p",
    "(p -> (q -> r)) -> ((p -> q) -> (p -> r))",
]


def verify_trace(proof):
    """Re-verify every step of a proof trace against the rules."""
    by_number = {}
    for step in proof.steps:
        f = step.formula
        j = step.justification
        if j.startswith("Axiom "):
            name = j.split()[1]
            schema = AXIOMS[name]
            subst = match(schema, f)
            if subst is None or substitute(schema, subst) != f:
                return False, f"step {step.number}: not an instance of {name}"
        elif j == "Premise":
            pass
        elif j.startswith("Detachment from steps "):
            nums = [int(x) for x in j.replace("Detachment from steps ", "").split(" and ")]
            a = by_number[nums[0]].formula
            imp = by_number[nums[1]].formula
            got = as_implication(imp)
            if got is None or got[0] != a or got[1] != f:
                return False, f"step {step.number}: bad detachment"
        elif j.startswith("Chaining from steps "):
            nums = [int(x) for x in j.replace("Chaining from steps ", "").split(" and ")]
            first = as_implication(by_number[nums[0]].formula)
            second = as_implication(by_number[nums[1]].formula)
            if first is None or second is None:
                return False, f"step {step.number}: chaining on non-implication"
            if first[1] != second[0] or Implies(first[0], second[1]) != f:
                return False, f"step {step.number}: bad chaining"
        else:
            return False, f"step {step.number}: unknown justification {j!r}"
        by_number[step.number] = step
    if proof.steps[-1].formula != proof.goal:
        return False, "final step is not the goal"
    return True, ""


def test_theorems():
    for target in REQUIRED_THEOREMS:
        proof = prove(target)
        check(f"proves {target}", proof is not None,
              f"{len(proof)} steps" if proof else "bounded search failed")
        if proof is None:
            continue
        check(f"sound (truth-table tautology): {target}", is_tautology(target))
        ok, why = verify_trace(proof)
        check(f"trace re-verified: {target}", ok, why)

    # Soundness guard: non-tautologies must not be proved.
    for non_theorem in ["p -> q", "p v q", "~p -> p"]:
        check(f"does not prove non-theorem {non_theorem}",
              prove(non_theorem) is None and not is_tautology(non_theorem))


# ---------------------------------------------------------------------------
# 4. Grounding
# ---------------------------------------------------------------------------

def test_grounding():
    cases = [
        # (world kwargs, statement, expected)
        (dict(ball_location="box", box_open=False, soil_moisture=22),
         "ball inside box", True),
        (dict(ball_location="box", box_open=False, soil_moisture=22),
         "box closed", True),
        (dict(ball_location="box", box_open=True, soil_moisture=22),
         "box open", True),
        (dict(ball_location="outside", box_open=True, soil_moisture=22),
         "ball outside box", True),
        (dict(ball_location="hand", box_open=True, soil_moisture=22),
         "ball inside box", False),
        (dict(ball_location="outside", box_open=True, soil_moisture=10),
         "soil dry", True),   # board threshold 30 in these cases
        (dict(ball_location="outside", box_open=True, soil_moisture=80),
         "soil wet", True),
        (dict(ball_location="outside", box_open=True, soil_moisture=80),
         "soil dry", False),
        (dict(ball_location="outside", box_open=True, soil_moisture=10),
         "plant wilted", True),
        (dict(ball_location="outside", box_open=True, soil_moisture=20),
         "plant needs water", True),
        (dict(ball_location="outside", box_open=True, soil_moisture=20),
         "plant wilted", False),
    ]
    ok = True
    for kwargs, stmt, expected in cases:
        board = ButtonBoard(World(**kwargs), dry_threshold=30.0)
        got = board.evaluate(stmt)
        if got != expected:
            ok = False
            print(f"    mismatch: {kwargs} {stmt!r} -> {got}, expected {expected}")
    check("statement evaluation matches world state (11 cases)", ok)

    try:
        ButtonBoard(World()).evaluate("the moon is cheese")
        check("unknown statement rejected", False, "no error raised")
    except ValueError:
        check("unknown statement rejected", True)

    # Derived conclusions.
    board = ButtonBoard(World(ball_location="box", box_open=False,
                              soil_moisture=22), dry_threshold=30.0)
    p = derive(board, "MustOpenBox")
    check("derives MustOpenBox (ball in closed box)", p is not None)
    if p is not None:
        ok, why = verify_trace(p)
        check("MustOpenBox trace re-verified", ok, why)
    check("does not derive CanTakeBall while box closed",
          derive(board, "CanTakeBall") is None)
    p = derive(board, "ShouldWater")
    check("derives ShouldWater (dry soil)", p is not None)
    if p is not None:
        ok, why = verify_trace(p)
        check("ShouldWater trace re-verified", ok, why)

    board2 = ButtonBoard(World(ball_location="box", box_open=True,
                               soil_moisture=80), dry_threshold=30.0)
    check("derives CanTakeBall (open box)", derive(board2, "CanTakeBall") is not None)
    check("does not derive ShouldWater (wet soil)",
          derive(board2, "ShouldWater") is None)
    check("does not derive MustOpenBox (already open)",
          derive(board2, "MustOpenBox") is None)

    # prove_from soundness spot-check: conclusions follow from premises.
    proof = prove_from(["p", "p -> q", "q -> r"], "r")
    check("prove_from chains premises", proof is not None)
    check("prove_from refuses non-consequence",
          prove_from(["p", "p -> q"], "r") is None)


# ---------------------------------------------------------------------------
# 5. Learning
# ---------------------------------------------------------------------------

def test_learning():
    r = run_learning_experiment()
    print(f"    threshold before: {r['threshold_before']:.1f}, "
          f"after: {r['threshold_after']:.2f}, true: {r['true_threshold']:.0f}")
    print(f"    accuracy before: {r['accuracy_before']:.3f}, "
          f"after: {r['accuracy_after']:.3f}")
    check("learning improves accuracy",
          r["accuracy_after"] > r["accuracy_before"],
          f"{r['accuracy_before']:.0%} -> {r['accuracy_after']:.0%}")
    check("learned threshold near true boundary",
          abs(r["threshold_after"] - r["true_threshold"]) < 5.0,
          f"learned {r['threshold_after']:.2f} vs true {r['true_threshold']:.0f}")

    learner = DryLearner(threshold=50.0)
    test_set = make_scenarios([10, 20, 40, 60])
    check("untrained accuracy is imperfect",
          learner.accuracy(test_set) < 1.0)
    for _ in range(6):
        for m, need in make_scenarios([5, 15, 25, 35, 45, 55]):
            learner.observe(m, need)
    check("trained accuracy reaches 100% on probe set",
          learner.accuracy(test_set) == 1.0,
          f"threshold now {learner.threshold:.2f}")


# ---------------------------------------------------------------------------
# 6. Demo
# ---------------------------------------------------------------------------

def test_demo():
    proc = subprocess.run(
        [sys.executable, "demo.py"], capture_output=True, text=True, timeout=120
    )
    check("demo runs without error", proc.returncode == 0,
          proc.stderr.strip()[-200:] if proc.returncode else "")
    out = proc.stdout
    for needle in ["Scenario A", "Scenario B", "ShouldWater", "MustOpenBox",
                   "Demo complete."]:
        check(f"demo output contains {needle!r}", needle in out)


def main():
    print("Logic Theorist Toy -- test suite")
    print("=" * 70)
    test_parser()
    test_theorems()
    test_grounding()
    test_learning()
    test_demo()
    print("=" * 70)
    passed = sum(1 for _, ok, _ in RESULTS if ok)
    failed = [(n, d) for n, ok, d in RESULTS if not ok]
    print(f"{passed}/{len(RESULTS)} checks passed")
    if failed:
        print("Failures:")
        for name, detail in failed:
            print(f"  - {name}: {detail}")
        sys.exit(1)
    print("All tests passed.")
    sys.exit(0)


if __name__ == "__main__":
    main()
