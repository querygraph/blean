# How BLean checks a file

## Native source

[parser.blood](../parser.blood) reads one token ahead in a UTF-8 source
buffer. It handles line comments and nested block comments. A binder
name lives only while resolving its scope. The expression representation
uses de Bruijn indices, so renaming a binder preserves the term id.
For a group like `(x y : α)`, the type of `y` must pass under `x` without
capturing it. The parser shifts only the indices free in the original
domain. The same operation handles dependencies under an inner binder.

[term.blood](../term.blood) stores children before parents, using 32-bit
indices into flat vectors. A table keyed by the whole node interns syntax.
A parallel vector counts the outer binders each expression can reference.
Zero means a closed term can use the empty environment in the evaluator.
Global names enter the lookup table after both signature and value have
been parsed. A source declaration can refer only to earlier declarations.

[nbe.blood](../nbe.blood) checks types by normalization by evaluation.
Each chunk owns its values, environment links, and memo tables. A lambda
or dependent function type closes over a body and environment. Applying a
closure binds a value without copying its body. The type of a lambda uses
a closure that infers its result type when applied. Each neutral local has
a fresh arena slot, including two hypotheses of the same type.

The checker validates annotations, let values and arguments even when
their values disappear during evaluation. It unfolds definitions and
keeps axioms, opaques and theorem proofs abstract. Conversion compares
functions on a common fresh argument. It can equate different proof
arguments after their functions agree and their common domain is known
to be a proposition. The test suite includes analogous negative cases
with data arguments and with distinct propositions.

The parser owns all writes until the module freezes. Blood's
`for_n_bounded` assigns consecutive groups of 256 declarations to tasks
and returns slots in input order. A worker may consult a previous signature
or unfold its body before its check finishes. Every group must succeed.
The first failing slot supplies the diagnostic. This mirrors the
[LeanOx scheduler](https://github.com/querygraph/leanox/blob/8fb200b2362621b0822d07e71c4e8b8c3dc81dac/proofs/Scheduler.lean).
[Schedule.lean](../proofs/Schedule.lean) proves coverage, disjointness,
order and an arithmetic bound for the chosen grain. The proof assumes the
runtime assigns and joins all tasks and the code implements the stated
formulas. It says nothing about the typing rules.

The native path has explicit resource limits. Syntax recursion is limited
to 192, lifting to 256 and evaluation depth to 512. The numeric universe
operand is bounded at 65,534. Each declaration gets two million evaluator
steps. Resource exhaustion is a decline. The language fragment and these
limits can exclude valid Lean. Unsupported syntax can be a parse error.
The UTF-8 lexer implements a simplified identifier grammar and does not
match Lean's full syntax or namespace rules.

## Independent replay

[export.blood](../export.blood) writes the checked graph in Lean 4.37's
NDJSON 3.1 format. The metadata identifies BLean as the exporter.
Declarations keep their names. Binder names become anonymous. Regular
definition heights are computed from the value's dependencies in one
forward pass. The oracle compares structural kernel digests, which
disregard binder names and numeric ids, then calls stock Lean's checker.

[main.blood](../main.blood) invokes Gruszka with an argument vector. The
only positive result for a full Gruszka check is exit 0 and the exact
line `accepted`. No subset or incremental mode is requested. For a source
check, a private directory holds the export for the duration of replay.
For `check` on external NDJSON and Susz, the entire check belongs to Gruszka.
`native` on NDJSON uses the kernel in [kernel-design.md](kernel-design.md)
instead. When enabled, LeanOx
handles only an explicit Gruszka decline on NDJSON. Its verdict names the
second checker. Keep inputs stable throughout a run.

## What we took from other kernels

The first three references were reviewed in source. The remaining entries
summarize the Rust checkers' own descriptions in the
[Lean Kernel Arena](https://arena.lean-lang.org/) on December 25, 2026.
The last column distinguishes current code from future experiments.

| Reference | Design idea | Use in BLean |
| --- | --- | --- |
| [LeanOx](https://github.com/querygraph/leanox/tree/8fb200b2362621b0822d07e71c4e8b8c3dc81dac) | Frozen stores, local memoization, ordered results and cross-checks | Shared module, private caches, scheduler proof and oracle |
| [slean](https://github.com/vjeux/slean/tree/7c0ecbd37a1114c367864e7873664d54f84c323b/engines/slean-kernel/src/nbe) | Evaluation on interned values and environments, checker shared with frontend | Closures and environment ids, checked export path |
| [Gruszka](https://github.com/jasisz/gruszka/tree/v0.4.2) | Binary export, delayed proof blocks, worker sessions and inferred Pi closures | Full external kernel and native closure design |
| [aitp](https://arena.lean-lang.org/checker/aitp/) | Paged terms, concurrent ingestion, specialized closed evaluation | Compare paged storage when native export input lands |
| [bee-lean](https://arena.lean-lang.org/checker/bee-lean/) and [lean-meat](https://arena.lean-lang.org/checker/lean-meat/) | Closure comparisons, scopes, bounded temporary storage | Closed-term detection and per-chunk reclamation. Measure symbolic comparisons next |
| [nano-lean](https://arena.lean-lang.org/checker/nano-lean/) and [sokonanoda](https://arena.lean-lang.org/checker/sokonanoda/) | Shared syntax and closure conversion | Hash-consed de Bruijn terms and closure-based equality |
| [kefir](https://arena.lean-lang.org/checker/kefir/) and its WebAssembly build | Prefix visibility and recursor reconstruction | Prefix lookup in Blood. Gruszka handles recursors |
| [con-ron](https://arena.lean-lang.org/checker/con-ron/) and [leap-kernel](https://arena.lean-lang.org/checker/leap-kernel/) | Relating implementations to formal models | The first model covers range arithmetic only |
| [hyperlean](https://arena.lean-lang.org/checker/hyperlean/) | Separate cold checking from incremental reuse | Always check the entire file today |

## Remaining work

1. Add a native, validating export reader for the supported fragment.
   Compare its accepted declarations and failures with the existing
   Gruszka path before widening coverage. Exercise sparse ids, forward
   references, malformed levels and invalid name graphs.
2. Extend conversion to symbolic universes, inductive families,
   constructors, recursor reconstruction, quotients, projections and
   primitives. Keep rejection fixtures alongside each addition.
3. Bring in LeanOx's module and frontend work in layers. Start with import
   closure and visibility, then elaboration, unification, tactics and
   typeclass search. Compare emitted environments and proof terms.
4. Follow slean and LeanOx through IR, runtime, compilation and Lake.
   Compare cold source builds, repeated builds and edit latency separately
   from kernel replay. A fast kernel alone cannot establish a fast compiler.
