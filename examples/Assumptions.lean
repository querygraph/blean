-- This module deliberately uses an axiom. Acceptance is conditional on it.
axiom givenProof (P : Prop) : P
theorem fromPostulate (P : Prop) : P := givenProof P

opaque hiddenType : Type := Prop
def aliasProp : Type 1 := Type
def anotherType : Type 1 := aliasProp
