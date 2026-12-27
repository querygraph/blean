theorem proofArgs (P : Prop) (F : P → Prop)
    (x : P) (y : P) (h : F x) : F y := h
