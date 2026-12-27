namespace Ferry

def board (free party : Nat) : Bool × Nat :=
  if party = 0 ∨ free < party then
    (false, free)
  else
    (true, free - party)

theorem receipt (free party : Nat) :
    ((board free party).1 = true ↔
      0 < party ∧ party ≤ free) ∧
    ((board free party).1 = true →
      (board free party).2 + party = free) ∧
    ((board free party).1 = false →
      (board free party).2 = free) := by
  unfold board
  split
  · simp
    omega
  · simp
    omega

end Ferry

def main : IO Unit := do
  for f in [:256] do
    for p in [:256] do
      let (yes, left) := Ferry.board f p
      IO.println s!"{yes} {left}"
