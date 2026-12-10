namespace IsolationPolicy

inductive Participant where
  | dot
  | software
deriving DecidableEq

def queueAllowed (p : Participant) (calculator viewer controls : Bool) : Bool :=
  p == .software && calculator && viewer && controls

theorem dot_preparation_only (c v g : Bool) : queueAllowed .dot c v g = false := by
  cases c <;> cases v <;> cases g <;> rfl

theorem paused_blocks (p : Participant) (c v : Bool) : queueAllowed p c v false = false := by
  cases p <;> cases c <;> cases v <;> rfl

theorem no_calculator_blocks (p : Participant) (v g : Bool) : queueAllowed p false v g = false := by
  cases p <;> cases v <;> cases g <;> rfl

theorem evidence_required (Observed Bound Verified : Prop)
    (onlyWithEvidence : Verified -> And Observed Bound) (v : Verified) : Observed :=
  (onlyWithEvidence v).1

end IsolationPolicy
