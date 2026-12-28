/- Inductive types with a marker in them. `test_blocks.py` puts other terms in
its place, so that all the rest is as Lean writes it. -/
prelude
import Init.Prelude

axiom marker : Nat
axiom Marker : Type
axiom Has : Nat → Prop
axiom size {α : Type} (_ : List α) : Nat
axiom Hold : Type → Type
/- Here a marker goes away when the type is reduced. -/
def Gone (_ : Nat) : Type := Nat
def Kind (_ : Type) : Type 1 := Type
/- This takes the name of `optParam`, which Lean leaves out of recursors. -/
def changed.{u} (α : Sort u) (_ : α) : Sort u := α → α

inductive Plain | mk (n : Nat) (h : Has marker) : Plain
inductive Chain | mk (n : Nat) (x : Chain) (h : Gone marker) : Chain
inductive Nest | mk (xs : List Nest) (h : Gone marker) : Nest
inductive Given | mk (n : Nat := marker) : Given
inductive Pair | one (n : Nat) | two (n : Nat) (h : Gone marker) : Pair
inductive Key (α : Type) (n : Nat) | mk (a : α) : Key α n
inductive Keyed | leaf (n : Nat) | mk (x : Key Keyed marker) : Keyed
inductive Wrapped | mk (n : changed Nat marker) : Wrapped
inductive Fam : Kind Marker | mk : Fam
mutual
inductive Left : Kind Marker | one (t u : Right) (h : Gone marker) : Left | two : Left
inductive Right : Kind Marker | mk : Right
end
mutual
inductive Upper | one (t : Lower) (h : Gone marker) : Upper | two : Upper
inductive Lower | mk (n : Nat) : Lower
end
inductive Index : Has marker → Type | mk (h : Has marker) : Index h
/- A family may not take the place of `Marker` in these, although every
recursor stays the same. -/
inductive Under | mk (f : Marker → Nat) : Under | nil : Under
inductive Deep | mk (f : (Marker → Nat) → Nat) : Deep | nil : Deep
inductive Held | mk (x : Hold Marker) : Held | nil : Held
inductive At : Type → Type | mk : At Marker
inductive Small : Type | mk (x : Marker) : Small
