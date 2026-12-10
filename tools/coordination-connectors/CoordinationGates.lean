import Std
namespace Coordination
inductive State where | pending | accepted | observed | unknown deriving DecidableEq
def mayReplay : State → Bool
  | .pending => true
  | _ => false
theorem unknown_not_replayed : mayReplay .unknown = false := rfl
theorem accepted_not_replayed : mayReplay .accepted = false := rfl
def admitted (authorized paused resources : Bool) : Bool := authorized && !paused && resources
theorem pause_blocks (a r : Bool) : admitted a true r = false := by simp [admitted]
theorem authorization_required (p r : Bool) : admitted false p r = false := by simp [admitted]
theorem bounded_step (n limit : Nat) (h : n < limit) : n + 1 ≤ limit := by omega
end Coordination
