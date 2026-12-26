# BLean kernel design review

December 25, 2026 · [Proposal](docs/kernel-design.md) · Lean 4.37.0 and 4.38.0-rc1

**Revise before using this kernel for trusted replay.** Keep the frozen store,
worker-local values, closure evaluator and guarded universes. The first milestone
should be a sequential checker with fresh locals, declaration-local caches and
independently derived reduction rules. It will give BLean a reference for
testing each sharing optimization.

The main risk is that a check can use the very fact it is meant to establish.
This can happen through a recursor rule, a native operation or a cache hit.
Requiring every task to succeed only works once those dependencies are acyclic.

I reviewed the working tree, including the unfinished `kernel/` draft. Blood
0.0.23 still rejects the full draft, so I could not test its verdicts end to
end. The probes below used temporary copies of the relevant Blood routines
and the two stock Lean toolchains. Arena case names refer to
[revision dd49b66](https://github.com/leanprover/lean-kernel-arena/tree/dd49b66306ea18da831673974ae7132a4054e834).

## Blockers for replay

### 1. Derive the whole inductive block before using its rules

[§6, question 4](docs/kernel-design.md#6-inductive-types) ·
[`iota` and `expand_major`](kernel/value.blood#L651)

**Require structural equality with the generated declarations.** I replaced
`fun motive minor => minor` in Arena's `tutorial/042_pUnitType` with this rule.

```lean
fun motive minor =>
  let x : motive PUnit.unit := minor
  x
```

Lean 4.38.0-rc1's `leanchecker --from-export` accepted the original and rejected
the variant with `Invalid recursor PUnit.rec`. Conversion erases the redundant
`let`, so the proposal would admit a wider set of exports. A separate
soundness risk arises if conversion can fire supplied rules while validating them.

Both [4.37 replay](https://github.com/leanprover/lean4/blob/v4.37.0/src/Lean/Replay.lean#L149-L165)
and [4.38 replay](https://github.com/leanprover/lean4/blob/v4.38.0-rc1/src/Lean/Replay.lean#L102-L193)
generate the block and compare stored records. Match Lean's expression equality
including its treatment of binder annotations. Wire IDs and JSON layout are
irrelevant. A small structural matcher can walk the expected syntax without
allocating a second permanent graph.

* Validate membership, parameter uniformity, result indices, field universes
  and strict positivity, including nested auxiliary families. A nested
  `Nonempty T : Prop` alongside `T : Type` must fail the mutual universe check.
* Validate the five 3.2 feature choices against their side conditions. Honor
  a disabled feature even when the inductive qualifies for it. Derive counts,
  recursive status, constructor order and exact rule bodies, including recursive
  calls. Check that recursor `k` agrees with the family's `isK`. Reserve
  auxiliary names and reject extra or hijacked members. Treat the quotient package
  similarly, checking its provenance, `Eq` prerequisite and versioned types.
* Check the block with a restricted view containing only the declarations
  needed at each stage. Execute only derived or structurally verified rules.
  Test `bugs/rec-rule-ill-founded`, `bugs/nested-rec-hijack`,
  `bugs/nested-in-prop-container` and `other/extra-rec` alongside the variant above.

### 2. Make visibility and validation part of every cache contract

[§§1, 5 and 8, questions 6–7](docs/kernel-design.md#8-parallelism-and-limits) ·
[`Machine`](kernel/value.blood#L53) · [reduction caches](kernel/value.blood#L780)

**Excluding resource failures from negative entries is insufficient.** In an
isolated Blood probe I registered `P : Type := Prop` at index 0. At limit 0,
`whnf(P)` returned the stuck constant. After raising the limit to 1, the same
machine still returned `P`. A reset machine returned `Prop`. Lowering the
limit after unfolding also left a usable `delta` hit. Both caches are read
before visibility is checked. This probe calls the reducer directly. A checker
that prevents invisible operands from ever reaching it rules out the first call.

[`lookup_decl`, `kind_of` and `constructor`](kernel/value.blood#L526) consult
the entire store. So do paths through recursors, quotients and implicit literal
dependencies. File order alone cannot protect these reads. Even a single
`def bad : False := bad` can pass a naive type check if its own signature is
visible. A later task's success cannot repair that circularity.

Give each task an immutable view of the allowed prefix, block phase, safety
mode and enabled primitives. Route every lookup through it. Validate indices,
arities and field ranges before speculative workers can dereference metadata.
Require exactly one validation task per declaration or atomic block. Then
induction on task order justifies accepting the file when every task succeeds.

Start with empty semantic caches per task and separate scratch state for
primitive admission. Reuse across extensions only for entries whose entire
dependency set is visible and unchanged, including any reliance on absence.
Invalidate every ID-indexed table together on arena reset. Cache a negative
answer only after all conversion paths finish. For example, differing arguments
to `f x := 0` still yield equal calls after unfolding. A failed shortcut, an
in-progress comparison or an exhausted budget must never establish inequality.

### 3. Separate checking syntax from inferring a value's type

[§§3 and 5, question 1](docs/kernel-design.md#3-locals) ·
[`Memo`](kernel/value.blood#L26) · [evaluation](kernel/value.blood#L395)

The proposal says “by closure” while the draft defines `CHECKED` alongside
per-value flags. The key matters because `(fun _ : Prop => True) Prop` evaluates to
`True` even though its argument has type `Type`. A previous check of `True`
cannot certify that application. Key full checking by the original node and
environment within the task. Check every domain, argument, let annotation,
value and lambda body before marking success. The inferred codomain may
remain lazy. Preserve the distinction between `Pi` and `PiOf`.

**Depth and type can work only under a stronger lifetime invariant.** A cached
result may refer only to locals reachable from its key, including their types.
Every use must preserve a consistent renaming of those locals. This includes
pending comparisons, thunks, inferred codomains and suspended reductions.
Popping a binder while a comparison still mentions `x : Bool` can give the
next `y : Bool` its ID and equate `fun _ => x` with `fun y => y`. A positive
cache entry can carry that mistake into another scope.

Keep [the current fresh-local approach](nbe.blood#L56) initially. Open both
sides of one binder comparison with the same fresh neutral. Reuse an ID only
after discarding all state that could observe it. Require all three
`bugs/binder-local-reuse*` cases, `bugs/open-term-cache-context` and
`bugs/pi-closure-context` to reject before experimenting with depth reuse.

### 4. Specify the versioned reduction rules independently of conversion order

[§§5–7](docs/kernel-design.md#5-inference-and-conversion) ·
[`iota`](kernel/value.blood#L675) · [literal expansion](kernel/value.blood#L559)

**Recursors applied to proofs.** The draft forces the major premise and can
call `whnf` before asking whether it is a proof.
[Lean 4.37](https://github.com/leanprover/lean4/blob/v4.37.0/src/kernel/inductive.h#L54-L107)
skips that normalization for proofs and uses large elimination to decide
structure expansion. The draft's legacy `!is_prop` guard misses valid cases.
Both stock kernels accepted `And.rec (motive := fun _ => Nat) (fun _ _ => 7) h = 7`
by reflexivity for an arbitrary `h : True ∧ True`.

I also queried 4.37's `Kernel.isDefEq` with the following definitions.

```lean
def r (_ _ : Nat) : Prop := False
theorem direct : Acc r 0 := .intro _ (fun _ h => False.elim h)
def observe (h : Acc r 0) : Nat :=
  Acc.rec (motive := fun _ _ => Nat) (fun _ _ _ => 7) h
```

With `p` taken directly from the theorem's stored body, the kernel equated
`observe direct` with `observe p`, and `observe p` with `7`, yet answered false
for `observe direct` versus `7`. The draft can unfold the theorem in that
last comparison. Preserve the distinction between an exposed constructor
and a proof that could reduce to one. Do not close successful comparisons
under transitivity. For [4.38](https://github.com/leanprover/lean4/blob/v4.38.0-rc1/src/kernel/inductive.h#L61-L94),
check the major family's large-elimination flag and the presence of rules.
Cover partial applications too, especially `other/rec-k-partial-eta`.

**Strings.** The draft always expands via `String.ofList`.
[4.38 projects UTF-8 bytes directly](https://github.com/leanprover/lean4/blob/v4.38.0-rc1/src/kernel/type_checker.cpp#L384-L394)
and leaves the proof field stuck. Stock 4.38 accepted
`renovation/161_stringToByteArray` even after I removed the declarations of
`String.ofList` and `Char.ofNat`. It rejected the Latin-1 variant and accepted
the size of `"aé"` as 3. Split this path by format. Include byte-array data,
size and out-of-bounds reads in the primitive specification.

### 5. Admit native arithmetic only against validated dependencies

[§7, question 5](docs/kernel-design.md#7-literals) ·
[`Known`](kernel/store.blood#L120) · [native operations](kernel/natural.blood#L79)

Suppose the file defines `Nat.add` to return zero, then defines `Nat.mul`
by the usual recursion using that addition. Both multiplication equations
hold on fresh variables relative to this file's `add`. Native multiplication
would disagree with unfolding on `2 * 3`. Require each helper used by an
equation to have been independently admitted first. Disable the candidate
throughout validation, including cache hits. Freeze the result before workers
start. Check the safety, types and constructor layouts of `Nat` and `Bool`
before assigning meaning to their literals or constructors. The draft ties
`Nat.succ` to bit 0 (`add`) and bypasses the worker's disable mask there.
Give it an independent guard. Keep absent built-ins distinct from legal
anonymous name 0.

A digest identifies the inputs it covers. It cannot establish correctness of
the Blood implementation. Pin a versioned, unambiguous encoding of the
transitive dependencies, including declaration kinds, safety, parameter order,
types, computational bodies, inductive metadata, rules and implicit primitives.
Check all theorem bodies and confirm their statements inhabit `Prop`.
Proof irrelevance justifies substituting proofs of the same proposition at
the logical level. It does not guarantee identical reduction behavior in the
draft, where [theorems unfold](kernel/value.blood#L780). For instance, hiding
the body of `direct` behind an opaque proof could leave the draft's `observe`
stuck instead of returning 7. This illustrates a change in reducibility. I
found no example where changing only a checked proof yields a different
numeral for one of the six operations. Include proof bodies in the first pins
until independence is established for each shortcut.

On a mismatch, disable the shortcut. Ordinary unfolding can get stuck, since
[4.38's well-founded fixpoint](https://github.com/leanprover/lean4/blob/v4.38.0-rc1/src/Init/WF.lean#L119-L145)
uses `Classical.choice`. Decline if a verdict requires an unavailable rule.
Test a modified helper with an unchanged root, plus `bad-prelude/nat-lor-sampled`,
`bad-prelude/unsafe-nat-false` and the `bugs/anonymous-name-*` cases.

## Representation findings

**Question 2 · [Flat environments](docs/kernel-design.md#2-values-and-exact-flat-environments).**
For one term in one arena, equal closure IDs imply equal captured bindings.
The converse fails for the bindings actually used. For `λ x, #64` with a closed domain,
only outer index 63 matters. [Unbinding](kernel/store.blood#L224) retains
bits 62 and 63. In Blood, changing only slot 62 produced different closure IDs
and identical lookups of `#64`. [The whole universe context](kernel/value.blood#L265)
can likewise distinguish instances differing only in an unused parameter.

I compared the mask algorithm with exact free-index sets on all 6,958,570
expression rows of the local 4.38-rc1 Init export. No used index was missed.
10,074 rows retained extra indices, including 2,568 whose resulting bound was
below 64. These are static counts. They cannot predict runtime cost.
Extra locals also propagate `OPEN`, which can suppress native reduction.
Treat it as “possibly open” and refine when the answer affects conversion.
Even an interning hit can require a full scan of the captured cells. Measure
cells copied and hashed, hits, peak memory and elapsed time against hash-consed
substitution on identical proofs. Include deep sparse and dense binders.

**Question 3 · [Guarded atoms](kernel/level.blood#L3).** The canonicality
argument works for generated forms. Each parameter atom guards its own
parameter, and every enabled atom is positive. Thus `imax` can gate its left
atoms by each right guard, and `succ` needs the unconditional 1.

To separate a constant atom, set exactly its guard to 1 and all other
parameters to 0. Any atom reaching its value there has a subset guard and
enough minimum value to cover it. For a parameter atom, raise its own
parameter above every competing offset plus one. Only that same parameter
with sufficient offset and a subset guard can match it. Mutual domination
therefore forces identical sorted antichains. This also justifies `leq`.
In isolated Blood tests, four rounds of `succ`, `max` and `imax` from zero and
parameters 0 and 127 produced 434 distinct forms matching direct evaluation
on all 49 assignments in 0–6. Validate raw parameter references before
normalization and treat width, product and offset limits as declines.

## Acceptance plan

1. **Make coverage explicit.** The saved 500-case native run has 91 correct
   accepts, 92 correct rejects and 317 declines, including 142 expected
   rejects. [The runner](tools/measure.py#L127) permits declines by default.
   Require actual verdicts for supported cases and compare per-case outcomes.
   Reserve `--full` for all 502 scored cases at this revision. The saved run
   lacks `cslib` and `navier-stokes-euler`.
2. **Test schedule independence.** Warm caches skip [charged work](kernel/value.blood#L815)
   and partially full arenas have less space. A task can therefore finish on
   one worker and decline on another. Use deterministic per-task budgets and
   reset points, or fixed chunks with identical initial state. Compare cold,
   warm and forced-reset runs at one and eight workers, including near-limit
   cases. Select the earliest failing task in file order.
3. **Exercise real limits before tuning.** A 1 GiB stack cannot turn overflow
   into a decline. Bound actual recursion or use explicit frames. Charge level
   products, environment copies and big integers. Enforce the bit cap on all
   results. For instance, [the current power check](kernel/natural.blood#L33)
   allows `2 ^ MAX_BITS`, which needs `MAX_BITS + 1` bits.
   [The current native reader](main.blood#L105) caps input at 128 MiB. Init
   alone is 396,791,172 bytes. Plan streaming input, checked index conversions
   and peak memory measurements before the [Mathlib comparison](BENCHMARKS.md).
4. **Keep independent replay through migration.** Run both versioned stock
   checkers on matching exports and retain explicit expectations for hostile
   preludes. Keep the source oracle and external `check` path while moving
   `.lean` onto the new kernel. Report native coverage and timing separately.
