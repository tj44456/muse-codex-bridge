"""Grounded vocabulary ("button board") over a tiny simulated world.

Design (from Ty's chain document, Drive 1slh): words become usable parts of
thinking when they are bound to things the system can recognize, reason
about, and act on -- the dog-button analogy. Here a small world (a ball, a
box, a plant, soil with a numeric moisture level) grounds a vocabulary of
objects, properties, and relations. Statements like "ball inside box" or
"soil dry" are evaluated against the world; facts and rules are encoded as
propositional formulas and the Logic Theorist prover derives conclusions
from them. The word "dry" starts with a wrong moisture threshold and is
corrected from feedback: predictions are checked against outcomes, and the
threshold moves. Accuracy before vs. after learning is measured on held-out
scenarios.

Standard library only. No network.
"""

from logic_theorist import parse, prove_from, show

# The world's hidden truth: soil counts as dry (plant needs water) when its
# moisture percentage is below this value. The learner does not know it.
TRUE_DRY_THRESHOLD = 30.0
WILT_THRESHOLD = 15.0


class World:
    """A tiny room/garden: a ball, a box, a plant in soil."""

    def __init__(self, ball_location="box", box_open=False, soil_moisture=22.0):
        self.ball_location = ball_location  # "box" | "outside" | "hand"
        self.box_open = box_open
        self.soil_moisture = float(soil_moisture)

    # -- grounded predicates ------------------------------------------------
    def ball_inside_box(self):
        return self.ball_location == "box"

    def plant_needs_water(self):
        return self.soil_moisture < TRUE_DRY_THRESHOLD

    def plant_wilted(self):
        return self.soil_moisture < WILT_THRESHOLD

    # -- actions -------------------------------------------------------------
    def open_box(self):
        self.box_open = True

    def take_ball(self):
        if self.ball_location == "box" and not self.box_open:
            raise RuntimeError("cannot take the ball: the box is closed")
        self.ball_location = "hand"

    def water_plant(self, amount=45.0):
        self.soil_moisture = min(100.0, self.soil_moisture + amount)

    def describe(self):
        return (
            f"ball: {self.ball_location}, box: {'open' if self.box_open else 'closed'}, "
            f"soil moisture: {self.soil_moisture:.0f}%"
        )


# --------------------------------------------------------------------------
# Button board: concepts bound to grounded referents
# --------------------------------------------------------------------------

class ButtonBoard:
    """Vocabulary whose words are bound to world objects/properties/relations.

    The word "dry" is bound through a moisture threshold that feedback can
    correct (see DryLearner). Other words are bound directly to predicates.
    """

    def __init__(self, world, dry_threshold=50.0):
        self.world = world
        self.dry_threshold = float(dry_threshold)

    def evaluate(self, statement):
        """Evaluate a button-board statement against the world.

        Supported forms:
          "ball inside box", "ball outside box", "box open", "box closed",
          "soil dry", "soil wet", "plant needs water", "plant wilted"
        Returns True/False. Raises ValueError on unknown statements.
        """
        w = self.world
        s = " ".join(statement.strip().lower().split())
        if s == "ball inside box":
            return w.ball_inside_box()
        if s == "ball outside box":
            return not w.ball_inside_box()
        if s == "box open":
            return w.box_open
        if s == "box closed":
            return not w.box_open
        if s == "soil dry":
            return w.soil_moisture < self.dry_threshold
        if s == "soil wet":
            return w.soil_moisture >= self.dry_threshold
        if s == "plant needs water":
            return w.plant_needs_water()
        if s == "plant wilted":
            return w.plant_wilted()
        raise ValueError(f"unknown statement: {statement!r}")


# --------------------------------------------------------------------------
# Propositional encoding + prover-derived conclusions
# --------------------------------------------------------------------------

# Rules of the little world, as implications between atoms.
RULES = [
    # If the ball is in the box and the box is not open, it must be opened.
    "BallInBox -> (~BoxOpen -> MustOpenBox)",
    # If the ball is in the box and the box is open, the ball can be taken.
    "BallInBox -> (BoxOpen -> CanTakeBall)",
    # Dry soil means the plant needs water; needing water means: water it.
    "SoilDry -> PlantNeedsWater",
    "PlantNeedsWater -> ShouldWater",
]


def facts_from_world(board):
    """Encode the currently perceived facts as propositional formulas."""
    facts = []
    if board.evaluate("ball inside box"):
        facts.append("BallInBox")
    if board.evaluate("box open"):
        facts.append("BoxOpen")
    else:
        facts.append("~BoxOpen")
    if board.evaluate("soil dry"):
        facts.append("SoilDry")
    return facts


def derive(board, goal):
    """Derive a conclusion (atom name) from perceived facts + world rules.

    Returns a Proof, or None if the conclusion does not follow.
    """
    premises = facts_from_world(board) + RULES
    return prove_from(premises, goal)


# --------------------------------------------------------------------------
# Feedback learning for the word "dry"
# --------------------------------------------------------------------------

class DryLearner:
    """Learns the moisture threshold for the word "dry" from feedback.

    A prediction "soil is dry" is checked against the observed outcome
    "the plant needs water". The learner keeps a bracket: the highest
    moisture seen that needed water, and the lowest seen that did not.
    The threshold is the bracket midpoint, so feedback tightens the
    bracket around the true boundary.
    """

    def __init__(self, threshold=50.0):
        self.threshold = float(threshold)
        self._lo = 0.0    # highest moisture observed to need water
        self._hi = 100.0  # lowest moisture observed to not need water
        self.history = []

    def predict_dry(self, moisture):
        return moisture < self.threshold

    def observe(self, moisture, plant_needs_water):
        """One feedback step. Returns True if the prediction was correct."""
        predicted = self.predict_dry(moisture)
        correct = predicted == plant_needs_water
        self.history.append((moisture, plant_needs_water, predicted, correct))
        if plant_needs_water:
            self._lo = max(self._lo, moisture)
        else:
            self._hi = min(self._hi, moisture)
        self.threshold = (self._lo + self._hi) / 2.0
        return correct

    def accuracy(self, scenarios):
        """Fraction correct on [(moisture, needs_water), ...] without learning."""
        if not scenarios:
            return 0.0
        hits = sum(
            1 for m, need in scenarios if self.predict_dry(m) == need
        )
        return hits / len(scenarios)


def make_scenarios(moistures):
    """Label moisture values with the world's true outcome."""
    return [(m, m < TRUE_DRY_THRESHOLD) for m in moistures]


def run_learning_experiment():
    """Train on feedback scenarios; measure accuracy before vs. after.

    Returns a dict with thresholds and accuracies (real measured numbers).
    """
    train = make_scenarios([5, 15, 25, 35, 45, 55, 65, 75, 85, 95])
    test = make_scenarios([8, 18, 28, 33, 38, 48, 58, 68, 78, 88])

    learner = DryLearner(threshold=50.0)
    before_threshold = learner.threshold
    accuracy_before = learner.accuracy(test)

    for _ in range(6):  # several feedback passes over the training set
        for moisture, needs in train:
            learner.observe(moisture, needs)

    accuracy_after = learner.accuracy(test)
    return {
        "threshold_before": before_threshold,
        "threshold_after": learner.threshold,
        "true_threshold": TRUE_DRY_THRESHOLD,
        "accuracy_before": accuracy_before,
        "accuracy_after": accuracy_after,
        "train_size": len(train),
        "test_size": len(test),
    }


if __name__ == "__main__":
    world = World()
    board = ButtonBoard(world)
    print("World:", world.describe())
    for stmt in ["ball inside box", "box closed", "soil dry", "plant needs water"]:
        print(f"  {stmt!r}: {board.evaluate(stmt)}")
    proof = derive(board, "MustOpenBox")
    print()
    print(proof.trace() if proof else "MustOpenBox not derivable")
    print()
    result = run_learning_experiment()
    print("Learning experiment:", result)
