import Std
namespace VMResourceBounds
def budget (ceiling hostFree guestFree : Nat) : Nat := min ceiling (min hostFree guestFree)
theorem below_ceiling (c h g : Nat) : budget c h g <= c := Nat.min_le_left _ _
theorem below_host (c h g : Nat) : budget c h g <= h := Nat.le_trans (Nat.min_le_right _ _) (Nat.min_le_left _ _)
theorem below_guest (c h g : Nat) : budget c h g <= g := Nat.le_trans (Nat.min_le_right _ _) (Nat.min_le_right _ _)
theorem larger_ceiling_does_not_create_capacity (c h g : Nat) : budget c h g <= min h g := Nat.min_le_right _ _
theorem guest_floor_rounding (b q : Nat) : (b / q) * q <= b := Nat.div_mul_le_self b q
end VMResourceBounds
