/-
The test gives `fine` the proof of `same`, which is wrong. The two sides then
differ in their last argument, but the first ones take for ever to compare,
as `x - 4294967296` unfolds that many times. Exported with
`leanexport Slow -- fine same` of Lean 4.38.0-rc1, this file being Slow.lean.
-/
axiom f : Nat → Nat → Nat

theorem fine (x y : Nat) (h : f (x - 4294967296) 0 = f (y - 4294967296) 1) :
    f (x - 4294967296) 0 = f (y - 4294967296) 1 := h

theorem same (x y : Nat) (_ : f (x - 4294967296) 0 = f (y - 4294967296) 1) :
    f (x - 4294967296) 0 = f (x - 4294967296) 0 := rfl
