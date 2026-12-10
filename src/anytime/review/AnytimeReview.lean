import Std
namespace AnytimeReview
-- All fixture values are scaled by the positive denominator 2560.
-- Three evaluations: B=192/2560, optimum=256/2560, U=384/2560.
-- Nine evaluations: B=255/2560, optimum=256/2560, U=258/2560.
-- The solver must independently produce these values. This does not prove
-- the continuous brightness objective, its Lipschitz assumption, or runtime.
theorem threeContainsOptimum : (192 : Int) <= 256 ∧ (256 : Int) <= 384 := by decide
theorem nineContainsOptimum : (255 : Int) <= 256 ∧ (256 : Int) <= 258 := by decide
theorem threeGap : (384 : Int) - 192 = 192 := by decide
theorem nineGap : (258 : Int) - 255 = 3 := by decide
theorem gapRatio : (192 : Int) = 64 * 3 := by decide
theorem tenHalvings : 2 ^ (10 : Nat) = 1024 := by decide

theorem tightenedBoundsReduceGap
    (bOld bNew optimum uNew uOld : Int)
    (hLower : bOld <= bNew)
    (hBracketLower : bNew <= optimum)
    (hBracketUpper : optimum <= uNew)
    (hUpper : uNew <= uOld) :
    bOld <= optimum ∧ optimum <= uOld ∧
    0 <= uNew - bNew ∧ uNew - bNew <= uOld - bOld := by omega
end AnytimeReview

