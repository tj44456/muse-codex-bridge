"""A Logic Theorist-style propositional theorem prover.

In the spirit of Newell, Shaw & Simon's Logic Theorist (1956): theorems of
propositional logic are derived from the Principia Mathematica axioms using
uniform substitution, detachment (modus ponens), and syllogism chaining.
Search follows LT-style heuristics -- matching against axioms, detachment
attempts, and chaining -- implemented as a bounded saturation over axiom
instances. The search is sound by construction: every derived formula is
either an axiom instance or follows from earlier formulas by detachment or
chaining, both of which preserve truth.

Formulas are built from Var, Not, and Or. Implication A -> B is represented
internally as Or(Not(A), B), exactly as in Principia, and displayed with the
arrow. The parser accepts strings like "(p -> q) -> (~q -> ~p)".

Standard library only. No network.
"""

from dataclasses import dataclass
from functools import lru_cache


# --------------------------------------------------------------------------
# Formula AST
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class Var:
    name: str


@dataclass(frozen=True)
class Not:
    arg: object


@dataclass(frozen=True)
class Or:
    left: object
    right: object


def Implies(a, b):
    """A -> B, represented as (not A) or B."""
    return Or(Not(a), b)


@lru_cache(maxsize=None)
def size(f):
    if isinstance(f, Var):
        return 1
    if isinstance(f, Not):
        return 1 + size(f.arg)
    return 1 + size(f.left) + size(f.right)


def subformulas(f, acc=None):
    if acc is None:
        acc = set()
    acc.add(f)
    if isinstance(f, Not):
        subformulas(f.arg, acc)
    elif isinstance(f, Or):
        subformulas(f.left, acc)
        subformulas(f.right, acc)
    return acc


def as_implication(f):
    """If f is (not A) or B, return (A, B); else None."""
    if isinstance(f, Or) and isinstance(f.left, Not):
        return f.left.arg, f.right
    return None


# --------------------------------------------------------------------------
# Parser and pretty-printer
# --------------------------------------------------------------------------

class ParseError(ValueError):
    pass


def _tokenize(s):
    tokens = []
    i = 0
    while i < len(s):
        c = s[i]
        if c.isspace():
            i += 1
        elif c == "(":
            tokens.append("(")
            i += 1
        elif c == ")":
            tokens.append(")")
            i += 1
        elif c in "~¬":
            tokens.append("~")
            i += 1
        elif c in "∨|":
            tokens.append("v")
            i += 1
        elif c == "→":
            tokens.append("->")
            i += 1
        elif c == "-" and i + 1 < len(s) and s[i + 1] == ">":
            tokens.append("->")
            i += 2
        elif c.isalpha() or c == "_":
            j = i
            while j < len(s) and (s[j].isalnum() or s[j] == "_"):
                j += 1
            tokens.append(s[i:j])
            i = j
        else:
            raise ParseError(f"unexpected character {c!r} at position {i}")
    return tokens


class _Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0

    def peek(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def take(self, tok=None):
        t = self.peek()
        if tok is not None and t != tok:
            raise ParseError(f"expected {tok!r}, got {t!r}")
        self.pos += 1
        return t

    def parse_expr(self):
        left = self.parse_or()
        if self.peek() == "->":
            self.take()
            right = self.parse_expr()
            return Implies(left, right)
        return left

    def parse_or(self):
        left = self.parse_unary()
        while self.peek() == "v":
            self.take()
            right = self.parse_unary()
            left = Or(left, right)
        return left

    def parse_unary(self):
        if self.peek() == "~":
            self.take()
            return Not(self.parse_unary())
        return self.parse_primary()

    def parse_primary(self):
        t = self.peek()
        if t == "(":
            self.take()
            inner = self.parse_expr()
            self.take(")")
            return inner
        if t is None or t in (")", "v", "->"):
            raise ParseError(f"expected a formula, got {t!r}")
        self.take()
        return Var(t)


def parse(s):
    """Parse a formula string. Operators: ~ (not), v or ∨ (or), -> (implies)."""
    parser = _Parser(_tokenize(s))
    f = parser.parse_expr()
    if parser.peek() is not None:
        raise ParseError(f"trailing tokens: {parser.tokens[parser.pos:]}")
    return f


def show(f):
    """Pretty-print a formula, using -> for implications and ¬/∨ otherwise."""
    if isinstance(f, Var):
        return f.name
    if isinstance(f, Not):
        inner = show(f.arg)
        if isinstance(f.arg, Or):
            return f"¬({inner})"
        return f"¬{inner}"
    imp = as_implication(f)
    if imp is not None:
        a, b = imp
        return f"({show(a)} → {show(b)})"
    return f"({show(f.left)} ∨ {show(f.right)})"


# --------------------------------------------------------------------------
# Substitution and matching
# --------------------------------------------------------------------------

def substitute(f, subst):
    if isinstance(f, Var):
        return subst.get(f.name, f)
    if isinstance(f, Not):
        return Not(substitute(f.arg, subst))
    return Or(substitute(f.left, subst), substitute(f.right, subst))


def match(schema, f, subst=None):
    """Match a schema (whose Vars are metavariables) against formula f.

    Returns a substitution dict on success, None on failure.
    """
    if subst is None:
        subst = {}
    if isinstance(schema, Var):
        if schema.name in subst:
            return subst if subst[schema.name] == f else None
        subst = dict(subst)
        subst[schema.name] = f
        return subst
    if isinstance(schema, Not):
        if not isinstance(f, Not):
            return None
        return match(schema.arg, f.arg, subst)
    if not isinstance(f, Or):
        return None
    subst = match(schema.left, f.left, subst)
    if subst is None:
        return None
    return match(schema.right, f.right, subst)


def schema_vars(schema, acc=None):
    if acc is None:
        acc = []
    if isinstance(schema, Var):
        if schema.name not in acc:
            acc.append(schema.name)
    elif isinstance(schema, Not):
        schema_vars(schema.arg, acc)
    else:
        schema_vars(schema.left, acc)
        schema_vars(schema.right, acc)
    return acc


# --------------------------------------------------------------------------
# Axioms (Principia Mathematica primitive propositions *1.2-*1.6)
# --------------------------------------------------------------------------

AXIOMS = {
    "A1": parse("(p v p) -> p"),
    "A2": parse("q -> (p v q)"),
    "A3": parse("(p v q) -> (q v p)"),
    "A4": parse("(p v (q v r)) -> (q v (p v r))"),
    "A5": parse("(q -> r) -> ((p v q) -> (p v r))"),
}


# --------------------------------------------------------------------------
# Proof representation
# --------------------------------------------------------------------------

@dataclass
class ProofStep:
    number: int
    formula: object
    justification: str


@dataclass
class Proof:
    goal: object
    steps: list

    def __len__(self):
        return len(self.steps)

    def trace(self):
        lines = [f"Proof of {show(self.goal)} ({len(self.steps)} steps):"]
        for s in self.steps:
            lines.append(f"  {s.number}. {show(s.formula)}    [{s.justification}]")
        return "\n".join(lines)


def _raw_steps(goal, known):
    """Ordered (formula, justification-tuple) steps deriving goal."""
    order = []
    seen = set()

    def visit(f):
        if f in seen:
            return
        seen.add(f)
        just = known[f]
        if just[0] in ("detachment", "chaining"):
            visit(just[1])
            visit(just[2])
        order.append((f, just))

    visit(goal)
    return order


def _transform(just, subst):
    """Apply a substitution to a justification tuple."""
    if just[0] == "axiom":
        return ("axiom", just[1], {k: substitute(v, subst) for k, v in just[2].items()})
    if just[0] == "lemma":
        return ("lemma", just[1], {k: substitute(v, subst) for k, v in just[2].items()})
    if just[0] in ("detachment", "chaining"):
        return (just[0], substitute(just[1], subst), substitute(just[2], subst))
    return just


def _expand_lemmas(goal, known):
    """Replace lemma justifications in goal's dependency closure by the
    lemmas' own axiom-level steps, so final traces verify against the
    axioms and rules alone."""
    def closure():
        seen = set()
        stack = [goal]
        while stack:
            f = stack.pop()
            if f in seen or f not in known:
                continue
            seen.add(f)
            j = known[f]
            if j[0] in ("detachment", "chaining"):
                stack.extend([j[1], j[2]])
            elif j[0] == "lemma":
                for lf, _ in LEMMAS[j[1]][1]:
                    stack.append(substitute(lf, j[2]))
        return seen

    while True:
        lemma_fs = [f for f in closure() if known[f][0] == "lemma"]
        if not lemma_fs:
            return
        for f in lemma_fs:
            _, name, subst = known[f]
            steps = LEMMAS[name][1]
            for lf, lj in steps:
                f2 = substitute(lf, subst)
                if f2 not in known:
                    known[f2] = _transform(lj, subst)
            known[f] = _transform(steps[-1][1], subst)


def _extract_proof(goal, known):
    """Build a Proof from the justification DAG recorded in `known`.

    known maps formula -> justification tuple:
      ("axiom", axiom_name, substitution)
      ("premise",)
      ("detachment", antecedent_formula, implication_formula)
      ("chaining", first_formula, second_formula)
      ("lemma", lemma_name, substitution)  -- expanded before extraction
    """
    _expand_lemmas(goal, known)
    raw = _raw_steps(goal, known)
    numbers = {f: i + 1 for i, (f, _) in enumerate(raw)}
    steps = []
    for f, just in raw:
        if just[0] == "axiom":
            subst_txt = ", ".join(
                f"{k} := {show(v)}" for k, v in sorted(just[2].items())
            )
            text = f"Axiom {just[1]}" + (f" ({subst_txt})" if subst_txt else "")
        elif just[0] == "premise":
            text = "Premise"
        elif just[0] == "detachment":
            text = f"Detachment from steps {numbers[just[1]]} and {numbers[just[2]]}"
        else:
            text = f"Chaining from steps {numbers[just[1]]} and {numbers[just[2]]}"
        steps.append(ProofStep(numbers[f], f, text))
    return Proof(goal, steps)


# --------------------------------------------------------------------------
# Bounded LT-style search (saturation over axiom instances)
# --------------------------------------------------------------------------

def _saturate(known, goal, max_nodes, max_derived=80000, vocab=None, goal_subs=None):
    """Apply detachment and chaining until goal is derived or fixpoint.

    Exploration is smallest-formula-first, which reaches short proofs
    quickly. Chaining results are restricted to goal vocabulary (when
    given) and to chains touching a goal subformula, keeping the
    derived set focused. Mutates `known`. Returns True iff goal derived.
    """
    if goal in known:
        return True
    import heapq
    import itertools

    def in_vocab(f):
        if vocab is None:
            return True
        if f in vocab:
            return True
        if isinstance(f, Not):
            return f.arg in vocab
        if isinstance(f, Or):
            return f.left in vocab and f.right in vocab
        return False

    # Indexes over implications currently known.
    by_antecedent = {}
    by_consequent = {}
    counter = itertools.count()
    worklist = []
    derived = 0

    def index(f):
        imp = as_implication(f)
        if imp is not None:
            by_antecedent.setdefault(imp[0], []).append((f, imp[1]))
            by_consequent.setdefault(imp[1], []).append((f, imp[0]))

    def add(f, just):
        nonlocal derived
        if f in known or size(f) > max_nodes or derived >= max_derived:
            return False
        known[f] = just
        derived += 1
        index(f)
        heapq.heappush(worklist, (size(f), next(counter), f))
        return True

    for f in list(known):
        index(f)
        heapq.heappush(worklist, (size(f), next(counter), f))

    while worklist:
        _, _, f = heapq.heappop(worklist)
        if f == goal:
            return True
        # Detachment where f serves as the antecedent of a known implication.
        for f2, b in list(by_antecedent.get(f, [])):
            if add(b, ("detachment", f, f2)):
                if b == goal:
                    return True
        imp = as_implication(f)
        if imp is not None:
            a, b = imp
            # Detachment: A known and A -> B just indexed.
            if a in known:
                if add(b, ("detachment", a, f)):
                    if b == goal:
                        return True
            # Chaining: (A -> B) with existing (B -> C).
            if in_vocab(a):
                for f2, c in list(by_antecedent.get(b, [])):
                    if not in_vocab(c):
                        continue
                    if goal_subs is not None and a not in goal_subs and c not in goal_subs:
                        continue
                    if add(Implies(a, c), ("chaining", f, f2)):
                        if Implies(a, c) == goal:
                            return True
            # Chaining: existing (C -> A) with (A -> B).
            if in_vocab(b):
                for f2, c in list(by_consequent.get(a, [])):
                    if not in_vocab(c):
                        continue
                    if goal_subs is not None and c not in goal_subs and b not in goal_subs:
                        continue
                    if add(Implies(c, b), ("chaining", f2, f)):
                        if Implies(c, b) == goal:
                            return True
    return goal in known


def _axiom_instances(pool, max_nodes, triple_terms=None):
    """All substitution instances of the axioms over the term pool.

    Three-variable axioms (A4, A5) draw substitution terms from
    `triple_terms` (goal vocabulary: subformulas and their negations);
    disjunction-pair terms from the wider pool rarely help there and
    explode the instance count.
    """
    instances = {}
    if triple_terms is None:
        triple_terms = [t for t in pool if size(t) <= 10]
    triple_set = set(triple_terms)
    pair_terms = list(triple_terms) + [
        t for t in pool if size(t) <= 9 and t not in triple_set
    ][:220]
    for name, schema in AXIOMS.items():
        names = schema_vars(schema)
        if len(names) >= 3:
            terms = triple_terms
        elif len(names) == 2:
            terms = pair_terms
        else:
            terms = pool
        combos = [{}]
        for var in names:
            combos = [
                {**c, var: term} for c in combos for term in terms
            ]
        for subst in combos:
            f = substitute(schema, subst)
            if size(f) <= max_nodes and f not in instances:
                instances[f] = ("axiom", name, subst)
    return instances


def _term_pool(goal, phase):
    subs = subformulas(goal)
    pool = set(subs)
    for f in list(subs):
        pool.add(Not(f))
        if isinstance(f, Var):
            pool.add(Not(Not(f)))
            pool.add(Not(Not(Not(f))))
    if phase >= 2:
        # Add disjunctions of small terms only (variables and their
        # negations), keeping the pool bounded so instance generation
        # stays fast.
        small = sorted(
            (f for f in pool if size(f) <= 4), key=lambda f: (size(f), show(f))
        )
        for x in small:
            for y in small:
                pool.add(Or(x, y))
    return sorted(pool, key=lambda f: (size(f), show(f)))


def _search(goal, max_nodes, use_lemmas):
    """Run the bounded search; return the `known` DAG or None."""
    known = {}
    triple_terms = [t for t in _term_pool(goal, 1) if size(t) <= 10]
    for phase in (1, 2):
        # Phase 2 admits larger intermediate formulas: some proofs
        # (e.g. double-negation elimination, the S combinator) route
        # through axiom instances bigger than the goal itself.
        bound = max_nodes if phase == 1 else max_nodes + 35
        pool = _term_pool(goal, phase)
        for f, just in _axiom_instances(pool, bound, triple_terms).items():
            known.setdefault(f, just)
        if use_lemmas and not _LEMMAS_BUILDING:
            _ensure_lemmas()
        if use_lemmas:
            for f, just in _lemma_instances(triple_terms, bound).items():
                known.setdefault(f, just)
        if _saturate(known, goal, bound, vocab=set(triple_terms),
                     goal_subs=subformulas(goal)):
            return known
    return None


def prove(goal, max_nodes=None):
    """Try to prove `goal` (a formula or a string) from the axioms.

    Returns a Proof, or None if the bounded search did not find one.
    Previously proved theorems (identity, double-negation introduction,
    contraposition) are reused as lemma schemas, as Logic Theorist reused
    its theorems; lemma uses are expanded back to axiom-level steps in
    the returned trace.
    """
    if isinstance(goal, str):
        goal = parse(goal)
    if max_nodes is None:
        max_nodes = size(goal) + 7
    known = _search(goal, max_nodes, use_lemmas=True)
    if known is None:
        return None
    return _extract_proof(goal, known)


# --------------------------------------------------------------------------
# Lemma schemas (theorems proved once from the axioms, then reused)
# --------------------------------------------------------------------------

LEMMA_SCHEMAS = {
    "identity": "p -> p",
    "dn_intro": "p -> ~~p",
    "contraposition": "(p -> q) -> (~q -> ~p)",
    "excluded_middle": "p v ~p",
    "dn_elim": "~~p -> p",
    "transitivity": "(p -> q) -> ((q -> r) -> (p -> r))",
    "exchange": "(p -> (q -> r)) -> (q -> (p -> r))",
}

LEMMAS = {}  # name -> (schema formula, raw steps [(formula, just_tuple)])
_LEMMAS_BUILDING = False


def _ensure_lemmas():
    global _LEMMAS_BUILDING
    if LEMMAS or _LEMMAS_BUILDING:
        return
    _LEMMAS_BUILDING = True
    try:
        # Build sequentially; each lemma may reuse the ones before it (the
        # expansion pass splices nested lemma uses back to axiom steps).
        for name, schema_str in LEMMA_SCHEMAS.items():
            schema = parse(schema_str)
            known = _search(schema, size(schema) + 10, use_lemmas=True)
            if known is None:
                raise RuntimeError(f"lemma schema {name} could not be proved")
            LEMMAS[name] = (schema, _raw_steps(schema, known))
    finally:
        _LEMMAS_BUILDING = False


def _lemma_instances(terms, max_nodes):
    """Instances of lemma schemas over goal-vocabulary terms."""
    instances = {}
    for name, (schema, _) in LEMMAS.items():
        names = schema_vars(schema)
        combos = [{}]
        for var in names:
            combos = [{**c, var: term} for c in combos for term in terms]
        for subst in combos:
            f = substitute(schema, subst)
            if size(f) <= max_nodes and f not in instances:
                instances[f] = ("lemma", name, subst)
    return instances


def prove_from(premises, goal, max_nodes=None):
    """Derive `goal` from `premises` (formulas or strings) by detachment
    and chaining only. Returns a Proof, or None.

    Sound relative to the premises: if the premises are true, the
    conclusion is true.
    """
    if isinstance(goal, str):
        goal = parse(goal)
    if max_nodes is None:
        max_nodes = size(goal) + 12
    known = {}
    vocab = set(subformulas(goal))
    for p in premises:
        if isinstance(p, str):
            p = parse(p)
        known.setdefault(p, ("premise",))
        vocab |= subformulas(p)
    if _saturate(known, goal, max_nodes, vocab=vocab, goal_subs=vocab):
        return _extract_proof(goal, known)
    return None


# --------------------------------------------------------------------------
# Independent truth-table checker (used by tests; not part of search)
# --------------------------------------------------------------------------

def _eval(f, env):
    if isinstance(f, Var):
        return env[f.name]
    if isinstance(f, Not):
        return not _eval(f.arg, env)
    return _eval(f.left, env) or _eval(f.right, env)


def is_tautology(f):
    if isinstance(f, str):
        f = parse(f)
    names = sorted({v.name for v in subformulas(f) if isinstance(v, Var)})
    for mask in range(1 << len(names)):
        env = {n: bool(mask >> i & 1) for i, n in enumerate(names)}
        if not _eval(f, env):
            return False
    return True


if __name__ == "__main__":
    for target in [
        "p -> p",
        "(p -> q) -> (~q -> ~p)",
        "~~p -> p",
        "(p -> (q -> r)) -> ((p -> q) -> (p -> r))",
    ]:
        proof = prove(target)
        print("=" * 70)
        if proof is None:
            print(f"NOT PROVED (bounded search): {target}")
        else:
            print(proof.trace())
            print(f"tautology check: {is_tautology(target)}")
