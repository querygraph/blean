def useTicket (P Q : Prop) (passIt : P → Q)
    (ticket : P) : Q :=
  passIt ticket

theorem passage (P Q R : Prop)
    (gate : P → Q) (ferry : Q → R) : P → R := by
  intro p
  exact ferry (useTicket P Q gate p)
