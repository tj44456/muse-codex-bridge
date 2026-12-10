"""End-to-end demo of the Logic Theorist toy.

Two readable scenarios, following the loop from Ty's chain design:
interpret -> propose -> calculate -> check -> act -> observe -> revise.

  (a) Plant watering: perceive "soil dry", reason to "should water",
      act, observe the soil become wet, revise.
  (b) Ball-in-box retrieval: reason that the box must be opened first,
      with a full proof trace, then take the ball.

Run: python3 demo.py
"""

from grounding import ButtonBoard, World, derive, run_learning_experiment
from logic_theorist import prove


def banner(title):
    print()
    print("=" * 70)
    print(title)
    print("=" * 70)


def scenario_plant():
    banner("Scenario A: the thirsty plant")
    world = World(ball_location="outside", box_open=True, soil_moisture=22.0)
    board = ButtonBoard(world, dry_threshold=30.0)  # learned threshold (see below)

    print(f"World: {world.describe()}")
    print()
    print("1. INTERPRET  -- the button board reads the world:")
    for stmt in ["soil dry", "soil wet", "plant needs water", "plant wilted"]:
        print(f"     {stmt!r} -> {board.evaluate(stmt)}")

    print()
    print("2. PROPOSE + CALCULATE -- the prover derives what to do:")
    proof = derive(board, "ShouldWater")
    if proof is None:
        print("     No derivation found; the toy would ask for help here.")
        return
    for line in proof.trace().splitlines():
        print("     " + line)
    print("     Conclusion: ShouldWater -- water the plant.")

    print()
    print("3. CHECK -- is the conclusion consistent with what we see?")
    print(f"     'plant needs water' is {board.evaluate('plant needs water')}, "
          "so watering matches the observed need.")

    print()
    print("4. ACT -- watering the plant...")
    world.water_plant()
    print(f"     World now: {world.describe()}")

    print()
    print("5. OBSERVE + REVISE -- read the world again:")
    for stmt in ["soil dry", "soil wet", "plant needs water"]:
        print(f"     {stmt!r} -> {board.evaluate(stmt)}")
    proof2 = derive(board, "ShouldWater")
    print("     ShouldWater derivable now?", proof2 is not None,
          "-- the goal is met, so the toy stops. Loop closed.")


def scenario_ball():
    banner("Scenario B: the ball in the closed box")
    world = World(ball_location="box", box_open=False, soil_moisture=70.0)
    board = ButtonBoard(world, dry_threshold=30.0)

    print(f"World: {world.describe()}")
    print()
    print("1. INTERPRET -- what the button board sees:")
    for stmt in ["ball inside box", "box open", "box closed"]:
        print(f"     {stmt!r} -> {board.evaluate(stmt)}")

    print()
    print("2. CALCULATE -- can the ball be taken right now?")
    proof = derive(board, "CanTakeBall")
    print("     CanTakeBall derivable?", proof is not None,
          "-- correctly blocked: the box is closed.")

    print()
    print("3. PROPOSE -- what must happen first?")
    proof = derive(board, "MustOpenBox")
    if proof is None:
        print("     No derivation found.")
        return
    for line in proof.trace().splitlines():
        print("     " + line)
    print("     Conclusion: MustOpenBox -- open the box first.")

    print()
    print("4. ACT -- opening the box, then reasoning again:")
    world.open_box()
    print(f"     World now: {world.describe()}")
    proof = derive(board, "CanTakeBall")
    print("     CanTakeBall derivable now?", proof is not None)
    if proof is not None:
        for line in proof.trace().splitlines():
            print("     " + line)

    print()
    print("5. ACT + OBSERVE -- taking the ball:")
    world.take_ball()
    print(f"     World now: {world.describe()}")
    print(f"     'ball inside box' -> {board.evaluate('ball inside box')} "
          "-- goal achieved.")


def learning_summary():
    banner("Learning: what the word 'dry' came to mean")
    r = run_learning_experiment()
    print(f"  True boundary in the world: moisture < {r['true_threshold']:.0f}% means dry")
    print(f"  Toy's starting guess:       moisture < {r['threshold_before']:.0f}% means dry")
    print(f"  After feedback training:    moisture < {r['threshold_after']:.1f}% means dry")
    print(f"  Accuracy on {r['test_size']} held-out scenarios:")
    print(f"     before learning: {r['accuracy_before']:.0%}")
    print(f"     after learning:  {r['accuracy_after']:.0%}")
    print("  The word 'dry' now points at the right part of the world,")
    print("  because feedback corrected its meaning.")


def theorem_showcase():
    banner("Theorem proving (Logic Theorist style)")
    proof = prove("(p -> q) -> (~q -> ~p)")
    if proof is None:
        print("  Contraposition not proved by the bounded search.")
        return
    print("  Contraposition: if p implies q, then not-q implies not-p.")
    for line in proof.trace().splitlines():
        print("  " + line)


def main():
    print("Logic Theorist Toy v0.1 -- a W3 prototype")
    print("A symbolic prover + a grounded vocabulary that learns from feedback.")
    scenario_plant()
    scenario_ball()
    learning_summary()
    theorem_showcase()
    print()
    print("Demo complete.")


if __name__ == "__main__":
    main()
