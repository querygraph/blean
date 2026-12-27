import Lean
open Lean Meta
set_option maxRecDepth 100000
set_option maxHeartbeats 0

-- The helper stays outside the export. Its body is copied into the second conjunct.
def sweep (p : Nat → Bool) : Bool :=
  Nat.allTR (1000000 - 0) (fun k _ => p (0 + k))

theorem afterRestart (w : Nat) (g : Nat → Nat → Bool) :
    sweep (fun i => g w i) =
      decide (Nat.allTR (1000000 - 0) (fun k _ => (fun i => g w i) (0 + k)) = true) :=
  Eq.refl (decide (Nat.allTR (1000000 - 0) (fun k _ => (fun i => g w i) (0 + k)) = true))

def discardArg (_ : Nat) : Nat := 0

-- The left proof requires comparing long sums of definitionally equal arguments.
-- The right proof needs an efficient comparison of two ways of writing one loop.
run_meta do
  let n := 6000
  let nat := mkConst ``Nat
  let fn ← mkArrow nat (← mkArrow nat nat)
  let .thmInfo later ← getConstInfo ``afterRestart | throwError "expected a theorem"
  withLocalDeclD `f fn fun f => withLocalDeclD `a nat fun a => withLocalDeclD `b nat fun b => do
    let side (x : Expr) : Expr := Id.run do
      let mut total := mkNatLit 0
      for i in [:n] do
        let atom := mkApp (mkConst ``discardArg) (mkApp2 f (mkNatLit i) x)
        total := mkApp2 (mkConst ``Nat.add) total atom
      return total
    let lhs := side a
    let first ← mkForallFVars #[f, a, b] (mkApp3 (mkConst ``Eq [1]) nat lhs (side b))
    let proof ← mkLambdaFVars #[f, a, b] (mkApp2 (mkConst ``Eq.refl [1]) nat lhs)
    let type := mkApp2 (mkConst ``And) first later.type
    let value := mkApp4 (mkConst ``And.intro) first later.type proof later.value
    addDecl (.thmDecl { name := `mixedBudget, levelParams := [], type, value })
