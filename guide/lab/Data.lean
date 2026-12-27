theorem proofArgs (P : Type) (F : P → Prop)
    (x : P) (y : P) (h : F x) : F y := h
