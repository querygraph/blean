# A general Lean kernel in Blood

December 27, 2026. The implementation is in `kernel/`. Historical
measurements below identify the versions they cover. See
[BENCHMARKS.md](../BENCHMARKS.md) for the Blood 0.0.25 comparisons.

## Goal and status

Check complete Lean exports in Blood with the same verdicts as the official
kernel, as fast as the best Rust kernels. There is no `GOALS.md` in the
repository or its history, so the target is "Remaining work" in `design.md`.

`blean native FILE.ndjson` uses this kernel. On the 492 small Arena cases it
gets all 492 right at one and at eight workers. It accepts every large
export tried, from Lean 4.34.0-rc2 to 4.38.0-rc1. On x86 Linux commit
`d2d84bb` got all 502 scored tests of the Arena right and declined none. The
Arena's own tool ran 513 of its 514 tests, and `init-prelude`, which our copy of
the set lacks, was run by hand with the same program. With eight workers on a
shared virtual machine Mathlib took 23.4 s and 5.2 GB there, `cslib` 9.1 s
and `navier-stokes-euler` 6.3 s. In four more runs of Mathlib, taking turns with
commit `8f64aa0`, it took 18.8 to 19.5 s and the other 23.6 to 24.4 s.

Seconds on an Apple M-series Mac with eight
workers, including reading the file:

| Export | Declarations | BLean | Gruszka |
|---|---:|---:|---:|
| Init 4.38.0-rc1 | 69,956 | 0.34 | 0.64 |
| con-leche | 48,612 | 0.70 | 1.15 |
| Cedar | 151,772 | 0.80 | 1.42 |
| Std | 123,818 | 0.58 | 1.04 |
| Mathlib | 838,926 | 7.39 | 11.28 |

Each is the best of three or four runs, with the two programs run in turn, on
December 27 at commit `d2d84bb`. BLean is built as for the Arena, with thin link-time
optimization and a profile of the first 1,738 declarations of Init
(`tools/arena-build.sh`). `make pgo` does the same with all of Init.
Gruszka is its own release build, which uses link-time optimization and no
profile; it has not been tried with one.

BLean took 34% less time on Mathlib and 39% to 47% less on the others. It also
executes fewer instructions, and the Arena ranks by those: 282 billion on Mathlib
against 406 billion for Gruszka. BLean uses more memory, 5.6 GB against 4.9 GB
on Mathlib. [BENCHMARKS.md](../BENCHMARKS.md) has the ranges.

The reference for every rule is the C++ kernel of Lean 4.38.0-rc1. Exports in
format 3.1 use the 4.37 rules where the two differ.

## 0. Two kernels

- `Checker` is the reference. It substitutes terms, follows the C++ code rule
  by rule, and forgets everything between declarations. Sections 1 to 6
  describe it.
- `Machine` is the fast kernel. It evaluates with closures and keeps what it
  learns. Section 11 describes it.

The fast kernel checks declarations and the types in safe inductive
blocks. In each such block it sees only earlier declarations while checking
the families, then the families as opaque constants while checking the
constructors. It can use the constructors when checking the recursors.
The reference kernel checks the rest of the block, including positivity,
uniform parameters, the generated recursors and their rules. It also
checks quotients and admits native operations. If the fast kernel cannot
finish or disagrees, the reference kernel rechecks the whole task.

So a mistake in the fast kernel that makes it say no costs time. A mistake
that makes it say yes is a soundness bug, and both kernels have to be trusted
for that. None of the files in the table needs the reference as a fallback.

In format 3.1 the reference kernel has the last word on more: on every declaration for
which the fast kernel used an odd equality (section 11).

## 1. Terms

`store.blood` holds what the file declares and is read-only while checking.
Binder names and annotations are omitted. Each term has a 16-byte row
with its operands, variable information, use count, arity and size. Two
side tables hold extra operands and full masks as needed (section 10).

For the reference, terms are interned by structure, so equal terms have equal
ids. The fast kernel does not rely on that. Its store skips the index, and
the few comparisons that need structural equality walk the terms.

`term.blood` gives each worker a private arena. Ids below `base` are the
file's, ids above are the worker's. A new term is looked up in the file's
index first. Each node also has its loose-variable bound and two flags: has
level parameters, has local variables. Substitution skips subterms the flags
rule out and is memoized within one call.

Substitution is the official algorithm, so each rule can be compared with its
C++ counterpart, and generated recursors can be compared by id.

## 2. What a task may see

One record is one task. In the reference, a task starts with empty caches and an empty arena.
Nothing learned in one is used in another.

- Lookup returns only safe declarations earlier in the file. Unsafe and
  partial ones are invisible to safe ones and are not checked, as in Lean's
  own replay.
- While a block's constructors are checked, its types are opaque constants.
  Its recursors become visible only after they match.
- Locals are never reused within a task. The Arena's `binder-local-reuse`
  cases show why this matters.
- Caches of inferred types and of checked types are separate.
- Each task has its own work limit. The earliest failing task decides the
  result, so the verdict should not depend on worker count or timing.

Reaching a limit fails the task as a decline. It never counts as "not equal".

## 3. Universes

A level is a maximum of guarded atoms. An atom is a constant or a parameter
plus an offset, and counts only if its guards are positive. Dominated atoms
are dropped and forms interned, so equal levels have equal ids.

## 4. Inference and conversion

Both follow the order of the C++ code, including cheap projections, lazy
unfolding by height, K, eta for functions and structures, and unit-like types.
Equality successes are cached. A failed comparison of arguments under one head
is cached only to avoid trying that shortcut again.

## 5. Inductive types

The block's recursors and computation rules are generated from its
constructors, and the supplied ones must have the same ids. Nested occurrences
become added families and are restored before comparing. The flags in format
3.2 are inputs that must be allowed, not values to recompute.

Each constructor is opened once. Its fields then serve the positivity check, the
minor premises and the computation rules. A recursor's type and each rule are
closed in one pass, and the parameters, motives and minor premises that all of
them share only once for the block.

Both kernels use this code, so comparing them says nothing about it. Only exports
with a known verdict do (`tests/test_blocks.py`, section 12).

## 6. Native arithmetic

Native operations are shortcuts for the file's own definitions.

- `add sub mul pow beq ble shiftLeft shiftRight` must satisfy their recursive
  equations on variables. The operation being tested is switched off, and only
  operations admitted earlier may help.
- `div mod gcd land lor xor`, `ByteArray.size`, `ByteArray.getAsNat!` and the
  string and byte-array types must have a pinned SHA-256 digest covering their
  definition and all it depends on. Theorems count by statement.

If a check fails, the definition unfolds normally. The pins come from the Init
exports of the official toolchains 4.34.1, 4.35.0, 4.36.0, 4.37.0 and
4.38.0-rc1, printed by `tools/pins.py`. A literal whose type has the right name
and holds data, but matches no pin, is declined. A type that holds no data is
no Lean version's, and the literal is rejected. Operations on large numbers are
charged for their size before they run. Blood's SHA-256 has not been audited.

Before format 3.2 a text literal stands for `String.ofList` of its characters, each made
by `Char.ofNat`. BLean takes these two by name. If the file gives them other types than
Lean does, its text literals are declined.

Lean drops `outParam`, `semiOutParam`, `optParam` and `autoParam` from the binder types
of a recursor, by name, and trusts the result. BLean drops them too, but types every
recursor. So a file that gives one of these names another meaning cannot get a proof
out of it. See `tests/test_names.py`.

Lean 4.37 and 4.38 also estimate the size of a power or a left shift
before computing it. For example, a one-word base of 2 and an exponent
of 16,777,216 use the full allowance of 134,217,728 bytes in that estimate.
An exponent one larger fails. A speculative comparison might ask for a
number Lean would never compute, so a worker that encounters this limit
retries the declaration in the reference kernel. Only a required computation
can cause a rejection. Exceeding BLean's own resource budget can still
cause a decline.

## 7. Reading and scheduling

The file is read in blocks of 32,768 terms (section 10). `load_fast.blood` accepts
only what lean4export writes: its exact spacing and key order, with ids counting up.
The last term tells how many there are, so their table can be made at once. A look at
one place in every 2 MiB and a short search from there find where each block starts.
Each block is read by one thread, which completes its rows in their place. As many
blocks are read at a time as there are workers. One more thread adds levels and
declarations in file order, and another indexes the names. Each kind of id has one
owner. The joining thread takes only the header, at the first byte, levels and
declarations. Any other record in an unusual form sends the whole file to
`load.blood`, which reads it on one thread, accepts keys in any order, and
rejects unknown or repeated keys, bad UTF-8, lone surrogates, forward
references and duplicate ids. Unused metadata may repeat. A second `format` is
declined.

Where the blocks start is only a plan. Each block must begin behind a newline and end
where the next one begins, and have the terms with exactly its ids. If one does not,
the strict reader takes the file.

A row needs the masks, the flags and the size of its parts. These stand in one word per
term, which the thread with that term's line writes once and all others can read. The word says
everything by itself, so it does not matter when another thread sees it. If it is not
there yet, because that block is still being read, the row waits until the rest of its
own block is done. Threads wait only for earlier blocks, so there is always one that
does not wait. With eight workers this happens to about one row in seven on Mathlib.

The common application line has two numeric operands. The positions of
the commas select a proposed layout for the two numbers. The 81 pairs of
widths from one through nine have distinct indices. Other text can give the
same index, so the parser still checks the punctuation, each digit, leading
zeros, the expected id, the newline and the bounds on both operands. It
advances only after those checks. Both numbers are then worked out together
from the 32 bytes just checked: one shuffle puts each digit in its place,
with zeros in front of a short number, and two rounds of multiplying and
adding neighbours do the rest. The slower path handles other layouts.

The original reader missed a key-order check and accepted an ill-typed definition
because a term with swapped keys got the id of another one (`ASTRA-REVIEW2.md`).
`graph_difference` now compares what the two readers build: names, levels,
terms, declarations, blocks and task order. `BLEAN_COMPARE_READERS=1` runs it.
They agree on Init, Std, Cedar, con-leche, all of Mathlib, and every small
case that the fast reader takes, there also with blocks of 1, 10 and 1,000 terms.

Checking has two passes. In the first, the fast kernel checks all tasks. In format 3.1
the reference kernel decides some of them there and then, in the same thread and without
an index. These are 8% of the declarations of navier-stokes-euler, 5% of those of cedar and 4% of
con-leche's. It was a third of navier-stokes-euler until two proofs in one argument could
count as an ordinary equality (section 11). That file then took three times as long.

For parallel checks of at least 8,192 tasks, it cuts the tree of names into 8 to
64 segments, if task indices fit in 32 bits and there are at most 16 names per
task. Declarations with neighbouring names use the same terms, so a worker that
takes a whole segment finds more of what it knows. Each segment keeps file order.
Workers take four tasks at a time from their segment and help finish the others
once all segments have owners. A worker going back to an earlier declaration
starts a fresh session, so nothing learned from a later one is ever used.

Otherwise the workers take consecutive runs in file order. Each worker claims a
run with one atomic increment. The length is set once per file to the task count
divided by four times the requested worker count, rounded down and clamped to
1–128. At eight workers, 96 tasks give runs of three and 4,096 give runs of 128.

A large file can take longer to come from the disk than the threads need to read it.
For such a disk, `BLEAN_START=+30` loads the first 30% of a file of 64 MiB or more by
themselves first, up to where a block starts, and checks them while the whole file is
loaded. The first part of an export is an export of its own. It has its own store, which
is complete before any worker sees it, and its declarations see nothing that comes later.
Once the whole file is there, that work stops, also in the middle of a declaration.

This is off unless it is asked for. It was on in two rounds of the Arena, and of six
rounds those two took the most processor time on Mathlib, 52.6 and 55.0 s against 41.0 to
47.9 s, and 1 GB more memory. The Arena's disk delivers the file about as fast as the
threads read it, at some 2.9 GB/s by another checker's report, and only about 2 GB of its
memory are free. On Morrobay under such conditions, with two workers, Mathlib took 53.2
and 59.4 s with the first part and 48.0 and 49.6 s without it.

What passed counts only if the whole file starts with the same graph: levels, lists,
literals, names, terms, declarations, inductive types and tasks (`start_difference`).
What is built in must be the same too. If `Nat`, `Bool`, `String`, one of their
operations or `eagerReduce` comes only later, nothing counts. The one exception is
`ByteArray.getAsNat!`, for Mathlib has it behind the cut. The first part has no declaration
of it then, so nothing that passed there uses it. The first part settles only definitions,
theorems and opaque constants. Inductive types, quotients and axioms are always checked
in the whole file, and so is everything that did not pass or was not reached. What goes
wrong in the first part says nothing. That part is read twice, the second time from memory.
Meanwhile one thread reads on from its end and drops the text, so that the disk does not
stop.

`BLEAN_START=n` cuts any file in two at `n` percent, reads it in blocks of five terms
and lets the first part finish, for tests. `BLEAN_START=+n` sets the cut in large files,
and 0 is no cut.

A run on a file of 64 MiB or more also writes a few lines to standard error that say
where its time went (`report.blood`): the size of the file and the memory that was free
at first, when the blocks were planned, the last block was read, the rows were complete
and the workers could start, when the first worker had no more to do, and when the work
was done. For reading and for checking they give the time in the program and in the
system, the page faults and the bytes read, as Linux counts them in `/proc/self/stat` and
`/proc/self/io`, and for how long some task of the machine waited for a processor, for
memory and for the disk, from `/proc/pressure`. One line sums what the threads that read
the file spent on each stage: waiting for their turn, in reads, on the lines, on what
other blocks had to tell, and handing blocks on, and says how long the thread that joins
the blocks and the one that indexes the names were busy. Where a count cannot be read,
the lines are shorter. They decide nothing. They are there because a round of the
Arena is the only measurement of Mathlib on its machines, and the time alone does not
say where it went.

In the second pass, the file is read again with an index
and the reference checks what was left, in file order. If the first pass used
the fast reader, the two graphs are compared first, and if they differ
everything is checked again. The earliest failure
is the verdict. If the first pass wastes much work on failures, the file is
probably wrong, and everything not yet checked goes to the second pass.

Once a declaration looks wrong, the workers put off all tasks behind it, and a
reduction that has begun there stops. The proofs that use a wrong definition can take
very long. The reference then decides about what was left up to that place. If it
finds an error there, that is the verdict. If not, both passes start again and put nothing
off. So a suspicion can cost time, but it never decides anything.

Workers are OS threads with 2 GiB of reserved stack. The build pins Blood
0.0.25. This includes the fix in 0.0.23 for triangular pair loops, a
pattern this code uses.

## 8. Known differences from Lean

- Nested occurrences that differ only in binder annotations are merged into
  one added family here. Lean 4.38 keeps them apart, so such a block could be
  wrongly rejected.
- Lean has no work limit. Files beyond ours are declined.
- A declaration may use only earlier ones. Lean's replay visits what a
  declaration needs first, so it also accepts a valid file in another order.
  BLean rejects that, as Gruszka does.
- Exports of format 3.1 are checked by the rules of Lean 4.37, whatever version
  wrote them. 4.35 and 4.36 do not use structure eta on proofs in a recursor step
  and reject what depends on it. 4.37 does, and the Arena's navier-stokes-euler,
  written by 4.34, needs it. We once took 4.36's rule for all of them, and only
  the full Arena set showed the mistake.
- `imax u (max v u)` and `max u v` have the same value for all `u` and `v`. Both kernels
  here see that, as Lean 4.38.0-rc1 does. Lean 4.36.0 to 4.37.1 refuse a declaration that needs
  it. The same goes for a few similar levels.
- If a copy of the prelude changes the body of `Nat.add` to return zero, both
  BLean kernels follow the supplied definition. Lean 4.37.0 and 4.38.0-rc1
  still compute the usual sum. With that artificial change, BLean accepts
  `Nat.add 2 3 = 0` by reflexivity and refuses the proof for 5. Lean accepts
  the proof for 5 and refuses the one for 0. On the ordinary prelude all
  three accept only the proof for 5.
- In `mk (x : Key T (f (T.leaf 0))) : T` a parameter of the nested occurrence uses an
  earlier constructor of the same type. Lean 4.36 and 4.37 accept that. Lean 4.38
  rejects it, and BLean does for both formats.
- Lean's reader wants consecutive ids. Gaps are accepted here.
- An inductive block without its recursors is declined. Lean adds them.
- Lean refuses to compute numbers over 128 MB even where the statement is true
  without that. Here such a proof can be accepted.
- Lean reserves names under `_nested` and the names of the quotient, and tells a
  `have` from a `let` when it compares recursors. These make no logical difference
  and are not checked.
- JSON that no exporter writes, such as `1e1` for 10 or a lone surrogate, is
  rejected.
- A blank line, ids near 2^63 and variable numbers near 2^20 are accepted.
- A file over 32 GiB is declined, and so is a text or a byte array of 2 GiB or more. Ids
  have 32 bits, and from 2^31 on a numeral in a term is a place in the table of large
  numbers. Until `0f3064e` the size of a byte array became a numeral without that limit,
  and both kernels accepted a wrong size for a string of exactly 2 GiB.

## 9. Response to the reviews

Adopted from `ASTRA-REVIEW1.md`: a sequential reference first, generated
recursors compared by syntax, explicit visibility, separate checked and
inferred caches, and earliest-failure reporting.

One claim there did not hold up. Changing a binder annotation in a supplied
recursor type is accepted by stock 4.38, so erasing annotations is right for
that comparison. A redundant `let` in a rule is rejected, as the review said.

From `LEAN-KERNEL-ARENA-RUST-LEADERS.md`:

| Idea | State |
|---|---|
| Walk both applications once when comparing arguments | Done in the fast kernel. The reference is still quadratic in the number of arguments. |
| Limit the work of the argument probe, then resume | Done: an eighth of the work so far, from 4,096 to 262,144 steps |
| Flat applications | Done in the fast kernel |
| Skip arguments that are proofs | Done, by the constant's own type |
| Keep facts between declarations | Done within a worker, for 30,000 values |
| Read large files in parallel | Done, see section 7 |
| Share closed, checked facts between workers | Measured and dropped, see section 13 |
| Test levels against an independent oracle | Not started |

From `ASTRA-REVIEW2.md`:

| Finding | State |
|---|---|
| Parallel reader accepts a wrong definition | Fixed, see section 7 |
| Header order, zero bytes, repeated format | Fixed |
| `reachability` rejected, unknown primitives | Fixed, with pins for 4.34.1 and 4.35.0 |
| Native exports in the test gate | `tests/test_native.py`, both oracles and a stricter fuzzer |
| LeanOx exit code taken as a verdict | Fixed. It needs a complete, consistent summary. |
| Reserved words as names in source | Fixed for all 115 or so that Lean 4.37 refuses |
| Read-ahead, shared levels, case chains, parameter lists | Bounded or remembered |
| Notes for every phase, also on failure | Done, `BLEAN_NOTES=1` |
| Test that delays the first block | Not done. No more blocks are read at a time than there are buffers for. |
| Levels with more than 128 parameters in the reference | Not done, declined |
| `discarded-argument-chain` | Fixed. Once comparing arguments goes too deep, unfolding comes first for the rest of the declaration. |
| 2 GiB stacks | Open |

## 10. Size on Mathlib

The Mathlib 4.38 export has 113,031,998 term records. A 16-byte row
takes the main table from 3.62 GB to 1.81 GB. The reader adds four rows
for built-in types in this file. The two extra tables below, names, levels,
declarations, buffers and workers' tables also contribute to the peak.

- Two 32-bit operands and a tag cover every form except `let` and projection.
  For those, the first operand indexes the first two fields in `details`.
  The second holds the last field. The file needs 305,989 such pairs.
- An application whose last argument is a variable with an index below 63
  has that index in the same word as the argument's id, if the id is below
  2²⁵. The evaluator and the check of a wanted type then read the value off
  the stack without a look at the variable's row. Everyone else gets the id.
- A 32-bit word holds the mask for loose variables 0 through 30. A set top
  bit indexes `upper`, which holds the 64-bit mask and the exact bound
  together with the universe flag. An application reuses a child's entry
  when all three agree. In this file that cuts the table from 8,729,767
  entries to 4,369,268. Two bounds above 63 can give the same mask,
  so the bound needs its own check. The separate lists for indices 63
  and up still apply.
- The remaining 24 bits hold the application arity, the universe flag,
  the use count and the size used by the evaluator. An arity of 255 asks
  for a full count when the exact arity matters. Sizes from 4,095 on
  saturate, above the evaluator's cutoff of 4,000. A function or a `let`
  has size 1, since as an argument it is one closure. One bit says that the
  head may reduce. Both encodings of repeated use (2 from the strict reader, 3
  from the parallel one) mean the same.

Its 4.8 million names are found through a table of ids that compares with the
names themselves. A map with the names as keys held each of them twice, which
took 250 MB more.

Each thread reads the text of a block into its own buffer, so the export is never held
whole. Mapping it instead made its pages count as BLean's memory, 12.5 GB on
Mathlib instead of 5.8 GB, and took twice as long to read Std. Only the strict
reader still maps the file.

The word that other rows see of a term (section 7) has its mask in the lower half, or the
index of a long one. The upper half has the flags, the size that counts at the head
of an application, the number of arguments, and the index if the term is a variable.
Two additions make the upper half of an application's word from those of its parts, and
the row follows from the word. For a lambda or function type whose children use only
indices below 31, the body's mask is shifted by one and combined with the domain's.
Larger indices still use the full masks and bounds. The words take 8 bytes per term
until the file is read. There is room for as many long masks as there are terms. Those
of a block come first in its part of that table, and memory that nobody writes to costs
nothing.

Numbers are read eight digits at a time and fixed words eight bytes at a time.
A thread counts the references to terms of its own block in their rows, up to two. For
those of other blocks it sets one of two bits in the term's word, and both counts are
put together at the end.

## 11. The fast kernel

**Values.** A closure pairs a stored term with an environment of just the
variables that term uses. Values and environments are interned. An
application is one head and one interned list of arguments. An argument of up to
4,000 nodes whose head cannot reduce is built at once, and any other waits
unevaluated. The limit was 12 at first, then 100 and 1,000. Building more of them
lets equal arguments have equal ids, and their values can be checked (below). The
first two steps saved 4% of the instructions or cycles on Mathlib each, and the last
one 1.8%. The head is the first cell of the interned list, so finding the list finds
the application.

Every argument sees to itself. A function, a `let` or an application that may reduce
waits where it stands, and what contains it is built all the same. A projection is
built with what it is taken from. All of these once held up everything around them.
Asking only the head saved another 0.8%.

A variable applied to arguments used to wait as well, in case it stands for a
function. While checking it seldom does, so the worker looks: if its value is
another variable, a constant or an application, nothing can reduce at that head,
and the application is built now. This took 1.2% of the instructions
and 2% of the cycles off Mathlib. Only the head of the application can
require that lookup. In `c (x y)` with `c` a constant, the worker can start
building the outer application immediately. It checks the variable `x`
when deciding whether to delay the argument `x y`.

An environment lists the variables its term uses, in order. The term's mask
gives those below index 63. For the others the worker works out a list per
term. Copying all variables in scope instead took 80 million cells in one
con-leche declaration.

**Frames.** While a closure is entered, its values lie on the worker's stack, each
where the number of its variable says, with gaps for what the term does not use.
Variables bound later go on top. So a variable below 63 is one load, and an argument
for a function without variables of its own is read where it lies. Older variables
still come from the environment. The masks say what a term uses, so nothing reads a
gap. That a term has no variable without a value is tested once, where it enters from
outside (`outside`): each binder adds a value, and a closure is made of values that are
there. This took 2.5% of the instructions off Init and Std.

The worker reserves 262,144 slots for values in a frame. A push that
would exceed this capacity fails. The worker records the failure even
when an attempted comparison catches it. The reference kernel then
decides the declaration. This limit applies to the fast pass only.

A short push writes a whole block if 16 slots are free. When fewer are
free, it checks the requested length and writes just that many, or
leaves the height unchanged on failure. Slots above the current height
may still contain ids from an earlier session. Advancing the height
without writing each new slot could bring back a discarded local.

Environments and applications of up to 16 cells, which are nearly all, are put
together in an array on the native stack. They go to the arena as one block of
fixed size, for which there is always room, and are then cut to length. Together
this took 7% of the instructions off Mathlib. The cells are collected from the last to
the first, and the hash to look them up is folded on the way, for the arguments of an
application as well as for the variables of a closure. A list that is found by its hash
is still compared cell by cell.

**Copies.** An export writes a function again with other variable numbers when it
stands under other binders. If numbering the variables in order makes two terms
equal, they are copies. A closure is a term and the values of its variables in
order, so copies over the same environment mean the same, and only the first is
made. A worker compares a new closure with the most recent 16 over
its environment. The chain links those closures in insertion order.
A table remembers the exact identity of every closure that falls out
of that search. Inserting the seventeenth moves the first to the table.
An environment can also serve as the arguments of an application.
If that happens, the application takes the place of the chain head
and the table takes over exact lookup. The worker can miss a copy
beyond the search limit. It still checks every returned id.

Two applications are compared with all their arguments side by side. Each pair first
gets a look at its kind, its size and its number of arguments, and variables are
settled with that. Most differences show there, before anything is compared in depth.

Two equal ids denote equal values. Different ids may also denote
equal values. Results of comparing the terms that underlie closures
can outlive a session. They refer to the rows of one store, so a
worker must stay with that store.

**Shared binders.** The type and body of a declaration often start with
the same domains. For example, in `id : (α : Type) → α → α` with body
`fun (α : Type) (x : α) => x`, both lists start with `Type` and then `α`.
The worker first checks the entire type, including every domain, the result
sort and the proposition requirement for a theorem. It keeps the locals
for the common prefix and checks the rest of the body in that frame.
Only identical stored domain ids extend the prefix. A different domain,
even one definitionally equal, ends it.

A domain unused in a function type still needs its sort. Once outside the
shared prefix the worker may leave a gap for that local if the body cannot
read it. This exception never applies to a shared binder, since the value
may use a variable absent from its type.

**Sessions.** After more than 30,000 open values a worker starts a fresh
session at the next declaration to keep its tables small. But a value that mentions no variable is closed: it
means the same in every declaration, and large files use the same ones all over.
So each worker keeps up to 262,144 closed values, with all it found out about
them, and a session ends by wiping the others. This took 5% of the instructions
off Mathlib, 15% off Std and 20% off Init.

Closed values have ids below a fixed bound and all others ids above it, in one
array, so wiping is cutting the array off. What is kept must never refer to
anything wiped: not a value, not an environment, not a list of variables, and no
mark such as "checked" without the type it stands for. When the closed part is
full, everything is wiped. The first session goes without a closed part, so a
small file does not pay for one.

A guess that takes too long is given up in the middle. Whoever catches that
restores the argument and term stacks. Scope exits also return the locals
taken during the guess. A list of universe levels once did, in a version that
was never published, and a wrong definition passed (`tests/test_nested.py`).

**Universe parameters** are numbered by position, so facts about one
declaration's parameters hold for the next one's. What `max`, `imax` and `succ`
came to is kept by their operands from session to session, and so is
the environment of each universe context, which gives a parameter its level. Lists
of levels are found by a hash over their cells, in a table that holds only their
numbers. The lists themselves stand one after the other in one vector, and the reader
keeps those of a block in the same way.

**Variables.** A variable is named by its exact type id and its position
among the variables of that type in scope. In `fun (x y : Nat) => x` the
two locals have different names, even if only one is used. Opening the
same binders again gives back the same names. A binder of an unrelated
type leaves those names alone.

Each type keeps a list of free locals. The worker takes the first one, or
makes a new one, and records it on a stack of active locals. Every scope
returns its locals in reverse order on success and on failure. The caller
owns the shared binders of a declaration until it has checked the body.
A result that still depends on an inner binder must retain the binder in
a closure. For a lambda, the worker caches the type of its fully
applied body on the function type only when that result contains no local.

The low bit of `Memo.pool` says whether a value contains a local. The
remaining bits hold the head of its free list. Only the worker can follow
that list. Before it wipes open values it cuts all such links from closed
types, including those left after an abandoned check. See
`tests/test_binders.py` and `kernel/value_test.blood`.

**Keys.** Equal terms can be split over environments in many ways, and so have
different ids. A key names the term with its environment substituted in. Keys
are worked out only once a declaration has taken 50,000 steps. They stop
failed comparisons from being repeated under other ids. Keys of shared terms
are remembered under any number of binders. They once were not below the 31st,
and one Mathlib declaration spent 47 of its 49 million steps there.
A part under binders that mentions none of them is made a value of its own, and
that keeps its key. This cut 72% of the work in eight of the heaviest Mathlib
declarations.

**Comparison.** Two applications of one constant are compared by their
arguments first, within the probe's limit. An argument is skipped if the
constant's type makes it a proof: when the other arguments agree, both proofs
have the same type. After the probe the order is the reference's. Unequal
pairs are remembered. A wrong "unequal" could only cause a fallback.

Most comparisons are of this kind, with nothing noted yet about either side. One look
at both records says so, and then the arguments come at once (`shared_head`). The
general way asks the same questions one by one. Astra ran all 7,059,233 such comparisons
of Mathlib both ways and recorded 41 fields at each return. All of them agreed,
including the answer and the step counts.

Two different applications are also equal if they are proofs of the same thing. To
see that, their type is worked out. On Mathlib this was done 6.6 million times and
found 70,000 proofs. So the worker notes of each constant whether its results live
in a universe that is never `Prop`, and does not ask about those. This leaves out
one way of saying "equal" and adds none.

Once one side is stuck, the other can only meet it at the end: before its last step it
has another head. So it is reduced to its normal form at once, and that is remembered.
Next to a literal, zero or a successor it still goes one step at a time, since an
offset can be taken off on the way. This took 2% of the instructions off Init and Std.

A full reduction also tries arithmetic. Lean does that here only if neither side has a
variable, and with one it can go through n additions to find that `x * n + x` is no
number. One con-leche declaration took 11.6 million steps for it. So with a variable the
full reduction gets 2,000 steps, and if they are too few the steps go on without
arithmetic (`tests/test_stuck.py`).

Values known to be equal form sets (union-find). A value joins the set of what it
reduces or unfolds to, and two values join if comparing them part by part finds them
equal. This replaced a table of equal pairs and took 1.3% of the instructions and 3%
of the cycles off Mathlib.

Other equalities are odd and join nothing. Lean's algorithm is not transitive: it may
find that x is y and that y is z, but not that x is z, if one of the steps needs eta,
two proofs of one proposition or a type with one value. Lean 4.37 and 4.38 keep equal
terms as pairs, so such an answer holds for its pair and no other. The same goes for
an answer that rests on an odd one. Odd arguments of one constant settle a comparison
only where Lean compares the arguments before it unfolds the constant, or where
unfolding is sure to find the same. Without this the verdict depended on what a worker
had compared before, and con-leche's `irrel_commit` was accepted, a true theorem that
Lean 4.37 does not get through. It costs 1.4% of the instructions on Mathlib.

For two proofs in one argument Lean compares their types. Since 4.38 no recursor looks
into a proof any more, and that finds what skipping them finds. For older exports the
types are compared, but after all other arguments, since they take long.

**How a proof is written, format 3.1.** For Lean before 4.38 that can matter. Take `A`,
`B` and `C` such that it finds `A = B` and `B = C` and misses `A = C`. A proof of `A = A`
can be used where `B = B` is wanted, and can reduce to one of `C = C`. Lean takes the types
of two proofs from the terms as written. In `let h : T := v` the variable has the type `T`,
even if `v` has another that is equal. The fast kernel cannot keep all this, since it is
fast by treating equal things as one.

So there its yes counts only if it used no odd equality. The reference kernel, which does
all this as Lean does, decides the other declarations at once. The rule is enough because
of what the fast kernel does keep: two proofs with one id are written alike. Without an
odd equality any two proofs that it found equal have one id. To keep that,

- a proof that waits in a thunk has its type compared before it is forced,
- the bodies of two functions wait in the same way,
- a proof does not join the set of what it reduces to.

Lean 4.37 also never reduces a proof that a recursor looks at. `Acc.rec` computes on
`Acc.intro …` but not on `(fun h => h) (Acc.intro …)`, and not on `h` in
`let h := Acc.intro …`. The fast kernel forces such a proof only if no step stands between
it and what is written. It does not tell the variable from its value, so a `let` with a
constructor of a proposition as its value counts as an odd equality.

Two different proofs in one argument of a constant are common, so they get a rule of
their own. If their types are equal in the ordinary way, the pair is *loose* and not odd.
Reduction and comparing part by part then treat both sides alike, unless it matters how
one of the two is written. The worker notes that it might (`looked`) when

- a recursor that makes data from a proof looks at one. That is `Acc.rec` and its like. Rule
  K needs only the type, and structure eta makes a constructor of any proof.
- a proof takes the place of a variable while a type is inferred without checking, and its
  type is not equal to the written one in the ordinary way. Lean would use the written one.

If a session has seen both a loose pair and one of these, the reference kernel decides
the declaration, and the worker starts a fresh session. Where Lean unfolds or takes a
recursor step before it compares arguments, a loose pair is no more enough than an odd
one (`in_order`).

Failed argument lists are still remembered by id and not by set: they say
something about those arguments and nothing about the values.

Arithmetic on literals usually comes before unfolding, but a summand can take
long to evaluate when the two sums are equal term by term. So an operation gets
2,000 steps in a comparison. If that is too few, the worker first tries to decide
the pair by unfolding, passing over such operations, for at most 50,000 steps. It
trusts only a "yes" from that attempt, and no odd one. Nothing else is noted, about
this pair or its parts. The Arena's `unfold-before-literal` went from 5.7 seconds to
4 ms, and the libraries cost the same as before.

**Unfolding by cases** (`value_cases.blood`). A match unfolds to a `casesOn`,
that to a recursor, and its rule to one case applied to a constructor's fields.
When the value looked at is a constructor, the worker binds the fields and goes
on in that case, and builds nothing in between. The shapes are read from the
definition and the recursor's rules, never from names. Rule K, families that
may be propositions, and values that are not constructors take the usual path.
This cut 13% of the cycles on Init and 2% on Mathlib.

A projection of a definition that has all its arguments, and whose body builds the
structure at once, evaluates only the field that is asked for. Native arithmetic
still comes first, and nothing is remembered about the structure. This took 1%
of the instructions off Mathlib.

When a definition selects a field of its last argument, the worker can
follow a chain of such projections and cache the final field. It checks
the structure name, field index and number of arguments at each step.
It still applies any remaining arguments to the selected field. If the
shortest valid chain needs more arguments than the call supplies, the
worker uses ordinary reduction.

An entry for a previously evaluated term holds its id, the universe
context, the variable values it read and the result. There are 16,384 of
them for applications, and for functions and function types that the export
uses more than once: to look here costs less than to collect the variables
of a closure. For a compact mask
that fits in eight consecutive positions, the worker can compare all
eight values on the stack at once. Only the positions selected by the
mask have to match. The order of the bits is reversed because de Bruijn
index zero is at the top of the stack. Sixteen padding slots below the
stack allow a full read even at its lower boundary. The same comparison
is available for an inferred type. Changing a used variable or the
universe context defeats the lookup.

Repeated applications outside that first table have another one. A
span of sixteen slots takes two comparisons. A wider span needs a
walk through the mask, and an entry has room for at most sixteen
variables. An application with more of them, or with variable 63 or higher,
goes to a third table of 1,024 entries. It compares up to 32 values and
finds an entry by a hash over all of them. Few applications are like
that, but some deep proofs evaluated the same ones thousands of times.
A collision can trigger another evaluation. All three tables forget
their contents at the session boundary. The first table also keeps applications that
the export uses only once: the function around them is often entered again with the
same values.

A closed term reads no values. Another table has the last value for each of its 131,072
places. The place says the lower bits of the term, and one word has the others, the
universe context and the value. It outlives a session, as closed values do.

The value of a constant keeps where its declaration is and what the constant does:
whether it unfolds, reduces by a rule, computes on literals or makes a structure. So
a reduction step finds that with the head and asks nothing else. A task sees only
earlier declarations. The number a worker may see grows until it starts from nothing,
so what it found about a constant stays true until then.

Each application row holds its argument count. The evaluator walks
the spine once, from the last argument to the first, handling variables, small
applications and constant heads directly. The caller has read the first row
already and passes it on. Only the variables mentioned in a closure's mask
have to be supplied. Those from 63 on are in a sorted list, and the environment has
its own in the same order, so one walk along both lists collects them. For a checked application, the worker advances
one frame as it consumes arguments and compares a shared prefix with
the previous application eight values at a time.

Place zero in the list of structural keys is a placeholder and has no
bucket. A real key gets one as soon as it is made. So if a session ends with
only the placeholder, there is nothing to clear. The open value table starts with
16,384 places and grows as before. The environment table starts with
65,536.

**Checking.** A lambda is checked against a function type binder by binder, so
its body is inferred once. That type is known to be one. If a domain is the very
term that the type has there, and reads the same values and universe levels, it was
checked with the type and is only evaluated. On Mathlib that is so for 61% of them.

Checking a term and then evaluating it would evaluate every nested argument once
per level above it. So an argument in which no reduction can start is evaluated
first, and then its value is checked (`verify`). That value is the term itself
with values in place of variables, and its parts are values already. A value
found checked is marked, so it is not checked again wherever it turns up. Terms
with a reduction in them are still checked as terms, because evaluating them
could drop a part that is wrong. This took 7% of the instructions and of the
cycles off Mathlib. A binder's domain is checked in the same way, and its value is
kept for the binder.

Terms often share the start of an application, as in `f a b c` and `f a b d`.
After checking an argument, the worker stores where the function's type stands,
under the application so far and its environment. The next application with the
same start, in the same environment, goes on from there. The term and
environment fix every value involved, so this is the same kind of fact as a
stored type. It skips about a quarter of the argument checks on Mathlib.

Values share their first arguments too. The type wanted for an argument depends on
the head and the arguments before it, and on nothing else. So the arguments that an
application has in common with the last checked one of the same head, from the first
on, are known to fit. They lie side by side in the arena, and eight are compared at
a time.

The type wanted for an argument is first compared with the type found without
building it (`stands`). A yes needs the same heads, arguments, universe levels
and environments that building it would give. A no only means it is built.
This settled 52% of the arguments on Mathlib. Sorts, a further 28%, were added
after that count.

The worker checks a run of arguments under a single function type. It
pushes the arguments once and advances a frame by one for each binder.
Only an exactly matching, already checked prefix can skip argument checks.
When the next binder needs reduction, the worker computes the intermediate
result, checks that it is a function type and starts another run.

**Calls.** A problem is one pointer to its text, so that results come back in
registers. Tables with a slot for each term are arrays of a fixed size inside the
machine, where a masked index needs no bounds check. What is mostly known, such as
the value of a variable, a constant or a normal form, is answered where it is asked
for, and only the rest costs a call. All this took about 4% of the instructions
off Mathlib.

**Limits.** Each declaration gets 100 million steps. The largest on Mathlib
takes 37 million, nearly all of them charged for large numbers. Steps and depth are
counted down, so one subtraction and one look at the sign are enough. A worker may go
400,000 levels deep in its 2 GiB of stack, which leaves 5,368 bytes for each. The
deepest chain of calls between two counted levels takes about 1,300. Long
environments and large numbers are charged by size, and so is storing a number:
counting down from a huge one used to fill the memory. More than 128 universe
parameters are left to the reference.

## 12. Testing the fast kernel

`tools/fuzz.py` changes valid exports. A third of the trials corrupt references
and compare the two kernels. A third rewrite the layout, with other key orders,
spaces and gaps in ids, and the verdict must stay the same. Some also repeat an
id or refer forward, which must not be accepted. The last third change the text
itself, a byte, a number or a word, and compare the two readers. They were added
after a faster reader had taken a missing number for a zero, which no trial of the
other kinds shows. After the fixes for the second review these all agreed:

- 3,000 trials on 223 small exports
- 800 trials on 221 exports of format 3.2, also checked by stock Lean 4.38
- 1,500 trials on exports from `tools/deep.py`, nested under up to 270 binders
- 200 trials on the first 12,152 declarations of Init, which exercises facts
  kept between declarations
- 5,400 trials after arguments were checked by value, half of them with a build
  that uses keys from the first step. The normal build starts at 50,000, which
  no small export reaches
- 2,700 trials after comparisons could put off arithmetic, a third of them with a
  build that puts it off after one step and a third with keys from the first step.
  The first of these also accepts five large exports and rejects every bad case
- 4,200 trials after equal values were kept in sets, with the same three builds.
  All three accept the large exports and Mathlib without the reference kernel, and
  the two special ones reject every bad case
- 320 trials on the first 47 to 60 MB of Init, con-leche, Cedar and Mathlib, half of
  them with that build

[lojok](https://github.com/pmatos/lojok) (MIT) has 3,318 small exports with the
verdicts of stock Lean. The 47 files it
accepts and Lean does not are the differences listed in section 8, and none of them
proves anything false. About
360 files leave out recursors and were run with a build that allows it. Builds with colliding
hashes, one entry in each table, keys from the first step, or a new session for
every declaration give the same verdicts.

Its author also plants mistakes to see whether the tests notice, and so do we, one
at a time. Of 14 in the fast kernel's tables our own cases caught three, and both
sets together missed nine. `tools/reuse.py` now writes 292 exports, most of them
wrong in one variable, universe level, binder or argument and next to a right one.
Stock Lean 4.38 and LeanOx agree on all of them, and they run with `make test`.
Another 30 mistakes were planted in conversion, reduction, keys and inductive
types. Three that could accept a wrong proof went unnoticed and have cases now: the
extra arguments of a match in the wrong order, one key for a term under one binder
and under two, and a family applied to other parameters than its own.

Eight mistakes are still not caught. Most leave out a comparison of types that
other checks imply, such as whether two proofs prove the same proposition. We
believe they are harmless because of that, but this is an argument, not a test.

Real proofs are changed as well, 13,896 of them in one place each. Both kernels
reject 8,311 and accept 5,570. Of the other 15 the reference declines 14, and none
gets opposite verdicts. The same holds for a build that gives up guesses at random.
Other builds look again at what a shortcut skipped: every closure that was given
back for a copy, every domain that was not checked, and at the end of each session
everything that was kept. They find nothing on the libraries.

`tests/test_blocks.py` checks 42 exports for each format. It varies the binders of
a recursor, field order, result types, universes and positivity. Lean 4.38.0-rc1
agrees on all 42. Lean 4.37.0 accepts one extra file, `constructor-in-key`,
the nested occurrence in section 8.
Four mistakes planted in the code for blocks were first noticed by the other exports
only, so twelve cases were added, and now these tests notice all four. Another 18
planted in the comparison of applications, the marks of constants and the hashes of
environments are noticed too.

Astra, an OpenAI Codex agent, reviewed these parts with tests of its own. Several of them
stay: `tests/test_nested.py` for guesses given up inside function types,
`tests/test_copies.py` for copies whose variables changed places, and those of the
machine's limits.

`tests/test_sets.py` is Astra's too. It builds 511 small exports on two exports of
Init, for Lean 4.37 and 4.38: x equal to y, y to z and then x to z, where one step
needs eta, proof irrelevance or a type with one value, as one file, as its start only,
and with a step that is wrong. Both kernels must say at 1, 2 and 8 workers what the
two Leans say. The fast kernel failed 112 of the first 408 before it told odd equalities
from others, all of them in the older format. Then 31 mistakes were planted in that part.
Those that could let something wrong pass were noticed, but for two: when only the first
of several pairs of proofs has its types compared, and when an odd answer about a long
sum is taken for an ordinary one. Astra's files for these (`proofTwo` and `nativeSum`)
notice both. They also showed that the kernel itself made a mistake of the second kind.
It noted the odd answer for the pair and found it there later. So it accepted a sum of
over 2,000 steps that is true, but that Lean 4.37 and the reference kernel refuse.

`tests/test_proofs.py` has 618 exports of format 3.1 in which it matters how a proof is
written, or what stands for the variable of a `let`. Lean 4.37.0 refuses 231 of them. The
last build without the rule in section 11 got 71 wrong. The same questions were first
asked in 15,794 files made in bulk. They missed one mistake that three of the large
exports showed: a step of reduction can lead to the variable of a `let`. Of 19 mistakes
planted in this part the tests notice 17. The other two let a proof join the set of what
it reduces to. At present no proof is ever reduced, so they change nothing.

Thirty-five more were planted in the code that keeps a closure's values on the stack.
The tests and exports noticed 26, and `kernel/frames_test.blood` was written for five
others, all about variables from 63 on or universe contexts. The last four change no
verdict: two take away a second look, one copies an environment for nothing, and one
lets the stack grow.

Against the build before those fixes, 75 of 1,000 layout trials fail. The
corruption trials alone, over 140,000 of them, never found that fault, because
they change numbers and not the form of a record.

Earlier runs found four other faults, now fixed: a crash while naming an
auxiliary type in an error message, unlimited work on very large numbers,
unlimited memory when counting down from one, and minutes spent on a file that
was already known to be wrong.

A blind spot remains. Both kernels share the store, levels and big numbers, so
a fault there shows up only against stock Lean.

## 13. What did not help

Measured on Init and Mathlib, and taken out again:

- Comparing unevaluated arguments by their text, with allowances from 32 to
  512 steps. In a sample of Mathlib, 55% of the argument comparisons that
  succeed differ only in what has been evaluated, but the failed looks cost
  more than the successful ones saved.
- Comparing by shape before evaluating the two sides.
- Longer sessions. Keeping 100,000 values instead of 30,000 takes 3% fewer
  instructions on Mathlib but more time, because the tables no longer fit in
  cache. Two million values with tables to match take 3.4% less and 13% more cycles.
  For the same reason a table that one large declaration grew starts small again in
  the next session.
- Sharing checked closed terms between workers. Checking them again takes
  about 1% of the steps on Mathlib, so this was measured and not built.
- The first attempts to fit terms in 16, 20 or 24 bytes instead of 32. The
  24-byte row saved 0.9 GB on Mathlib but took 2% longer because its facts
  had to be unpacked. The current 16-byte row has a different layout
  (section 1).
- Remembering the last delayed value of a term, as is done for evaluated ones.
- Building applications and environments from an argument's value when it is
  already known.
- Comparing two closures of one term by their variables first. It saved 1%,
  which is not worth another way to say yes.
- Keeping each table's keys next to its values. Tables that are asked much have
  it now. That saves 0.1%.
- Environments in the order of the stack, so that the values of a closure without gaps
  go back as one block. It saves 0.2% of the instructions, but in a few declarations a
  probe then ran out at another place, and Mathlib took 0.2% more steps.
- `--opt 3`, which changed nothing. Link-time optimization did not help at first
  either. Later its thin form took 5% off, and the build uses it. The full form
  takes 20% to 24% more instructions than the thin one. Training the build on other
  files brings nothing.
- Runs of tasks that start long and shrink. Expensive declarations stand
  together in Std, and one worker got them all. Fixed runs of 128 instead of 32
  save 3% of the cycles on Mathlib.
- Keeping terms that are used only once. Larger tables of recent values did not
  help at first either, and saved 0.7% once evaluation had become cheaper.
- Finding a structure's field without evaluating the structure's other fields, in
  general. One form of it pays (section 11).
- Looking up keys by the keys in the environment. It halves the work in the
  worst declaration and adds 6% to all of Mathlib.
- Laying out an environment in the arena and not in a buffer first. It takes 1%
  more instructions and at most 1% fewer cycles.
- Checking a term's id in the export against the digits it must have, and not
  reading it. Loading takes 5% fewer instructions but 13% more cycles.
- Checking large applications, and those headed by a local variable, by their
  values too. It changed nothing.
- A second caller for the main comparison function. The compiler then no longer
  merged it into its caller, and every library cost 11% more instructions.
- Replacing arguments by the root of their set when an application is built. The
  root may be the value that is not reduced yet, so reduction went in circles.
- A recursion limit of 600,000 instead of 400,000. It helps one test of the Arena
  and slows four, and it leaves less of the stack to spare.
- Letting one term stand for all that differ only in the numbers of their loose
  variables, as [Diesis](https://github.com/michaelreaton/Diesis) and lojok do. The
  evaluator then takes 8.7% fewer instructions on the first 100,000 declarations of
  Mathlib. But the matches are spread over all 108 million open terms of the whole, and
  Astra's fastest search for them, at 128 instructions a term, costs 5.7%. On a thread
  of its own it would add two or three seconds. Looking only near a declaration, only in
  types and definitions, or only when a worker needs it loses the gain. Looking among
  the closures over one environment brings 5% (section 11). A search while the file is
  read may still pay.
- Leaving the type of a checked application as a term until it is asked for. 1.4% to
  2.7% more instructions, since most are asked for at once.
- Comparing the types of two proofs before the other arguments, for older exports. 2.6
  times the instructions on Std. Not skipping proofs there at all takes 72 billion on
  Lean's own export instead of 29.
- Remembering values for all copies of a term at once. On the first 100,000
  declarations of Mathlib 24% of the evaluations repeat one of the same session
  exactly, and 40% if copies count as the same. But looking costs about as much as it
  saves.
- Turning terms that are evaluated often into a short program that reads its values
  from an array. 2% more instructions if made at the third evaluation, and still
  0.3% more at the twelfth.
- Keeping function types as functions are kept, or functions without variables in the
  table of constants. 0.3% and 0.5% more.
- Reading the rows of a declaration before it is checked. The cycles stay the same.
- Hashing and comparing environments with vector instructions.
- Argument probes of 256, 1,024 or 32,768 steps instead of 4,096.
- Comparing an application's type with the wanted one before building either. The
  type is usually needed again, so Mathlib took 0.4% more instructions.
- Checking applications as terms, and building their arguments only when two types
  do not agree term by term. On Std 92% of them agreed, and Mathlib needed half
  the evaluations. But one checked value is found again by its id, and terms had
  to be compared each time, so Mathlib took 76% more instructions.
- Checking applications of theorems as terms and other arguments as values.
- Unfolding down to where a definition's own parameters end, and sharing that
  between applications with more arguments.

- Skipping arguments that a definition never reads, and settling applications of
  an inductive type by their arguments alone. No fewer cycles, and up to 1% more
  instructions.
- Looking up an environment once per application. At most 0.4%.

Session length trades time for instructions. With eight workers on Mathlib:

| Values kept | Instructions | Cycles | Seconds |
| ---: | ---: | ---: | ---: |
| 30,000 | 481 G | 188 G | 9.8 |
| 100,000 | 461 G | 199 G | 10.2 |
| 300,000 | 452 G | 217 G | 11.2 |
| 1,000,000 | 444 G | 228 G | 11.8 |

The longer ones also had larger tables of recent results. We keep the fastest,
although the Arena ranks by instructions.

Bounds checks take 16% of the instructions and 5% of the cycles on Std. This was
measured by taking them out of the compiler's output. They are spread over the
whole kernel, and a proof checker should keep them. By an estimate for x86-64 they
are 8% of the instructions on Mathlib now, and overflow checks 2%.

Reading Mathlib takes 1.7 of 11.2 seconds with eight workers in a shared virtual machine
with x86-64 processors. While one thread built all rows it was 4.0 of 13.3 seconds, since
the parsers waited for that thread.

The system only promises the memory of a large new table. If a page of it is read before
it is written, it first shows a page of zeros that all share. The first write has to put
another one in its place, and every processor that runs a thread of the process must
forget the old one. In that virtual machine, with Linux 6.8 and eight threads, this took
270 microseconds a page. A page that is written first took 4. A table that is looked up by
hash is always read first, and the words that the threads of the reader tell each other
often are. So a new table of this kind gets one write to each page before its first use
(`zeros`, `Board.prepare`), and the workers have fewer of them. With both changes Mathlib took
13.3 seconds instead of 16.4 there, with 4 instead of 16 seconds of processor time in the
system.

On Mathlib two thirds of the steps are comparisons, but only 7% of those
repeat an earlier one of the same worker. Declarations that take over 20 ms
are 5% of the time, so the cost lies in ordinary small ones. Of the
applications built, 63% give a value that already exists.

The workers finish within 1.4 ms of each other on Mathlib, and planning who checks
what takes 30 ms. Eight workers take about as many instructions as one. On short
exports a single run of 128 tasks could leave every other worker idle. With shorter
runs two of them, with deep terms, take 19 ms where they took 67, and 27 ms where they
took 54.

Counted on Init before unfolding by cases, half of the unfoldings repeated work
from an earlier session. Keeping more values avoids that but costs as much in
cache misses, so making fewer values per step is what pays.
