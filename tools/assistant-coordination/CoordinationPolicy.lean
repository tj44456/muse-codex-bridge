-- Abstract bookkeeping only. Assumes that approved and observed predicates accurately represent real checks.
-- Does not prove authentication, Python execution, persistence, client delivery, resource bounds or security.
namespace CoordinationPolicy

def MayDispatch (approved paused recovery unresolved : Prop) : Prop :=
  approved ∧ ¬ paused ∧ ¬ recovery ∧ ¬ unresolved

theorem dispatch_requires_approval {a p r u : Prop}
    (h : MayDispatch a p r u) : a := h.1

theorem paused_blocks_dispatch {a p r u : Prop}
    (hp : p) : ¬ MayDispatch a p r u := by
  intro h
  exact h.2.1 hp

theorem unresolved_blocks_dispatch {a p r u : Prop}
    (hu : u) : ¬ MayDispatch a p r u := by
  intro h
  exact h.2.2.2 hu

def VerifiedApplication (computed intendedOutcomeObserved independentEvidence : Prop) : Prop :=
  computed ∧ intendedOutcomeObserved ∧ independentEvidence

theorem verification_requires_observation {c o e : Prop}
    (h : VerifiedApplication c o e) : o := h.2.1

theorem computation_alone_does_not_suffice {c o e : Prop}
    (missing : ¬ o) : ¬ VerifiedApplication c o e := by
  intro h
  exact missing h.2.1

end CoordinationPolicy

