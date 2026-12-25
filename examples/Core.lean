def ident (α : Type) (x : α) : α := x

def compose (α : Type) (β : Type) (γ : Type)
    (f : β → γ) (g : α → β) (x : α) : γ :=
  f (g x)

def specialize (α : Type) (β : α → Type)
    (f : ∀ x : α, β x) (x : α) : β x :=
  (fun (g : ∀ x : α, β x) => g x) f

def holds (P : Prop) : Prop := P

theorem selfImp (P : Prop) : P → P :=
  fun (h : P) => h

theorem forward (P : Prop) (h : P) : holds P :=
  let proof : P := selfImp P h; proof

theorem useForward (P : Prop) (h : P) : P := by exact forward P h

theorem proofArgs (P : Prop) (F : P → Prop) (x : P) (y : P) (h : F x) : F y := h

theorem etaArgs (α : Type) (F : (α → α) → Prop) (g : α → α) (h : F g) :
    F (fun (x : α) => g x) := h

theorem swapArgs (P Q R : Prop) (f : P → Q → R) : Q → P → R := by
  intro q p
  exact f p q

def applySecond (α : Type) (β : α → Type) (_f g : ∀ x : α, β x) (x : α) : β x := g x
