prelude
inductive N : Type where
  | z : N
  | s : N → N
structure String : Type where
  data : N
def s : String := "abc"
