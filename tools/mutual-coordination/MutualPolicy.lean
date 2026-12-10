namespace MutualCoordination

def canDispatch (standing paused supported known capacity : Bool) : Bool :=
  standing && !paused && supported && known && capacity

theorem pause_blocks (a s k c : Bool) : canDispatch a true s k c = false := by
  cases a <;> cases s <;> cases k <;> cases c <;> rfl

theorem unknown_blocks (a p s c : Bool) : canDispatch a p s false c = false := by
  cases a <;> cases p <;> cases s <;> cases c <;> rfl

theorem unsupported_blocks (a p k c : Bool) : canDispatch a p false k c = false := by
  cases a <;> cases p <;> cases k <;> cases c <;> rfl

theorem receipt_needed (Followup Observed : Prop) (rule : Followup → Observed)
    (followup : Followup) : Observed := rule followup

end MutualCoordination
