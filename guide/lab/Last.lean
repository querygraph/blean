def lastOne (α : Type) (x y : α) : α := y
def atPoint (α : Type) (β : α → Type)
    (f g : ∀ x : α, β x) (x : α) : β x := g x
