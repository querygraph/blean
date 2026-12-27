# A general Lean kernel in Blood

December 25, 2026. This describes the code in `kernel/`. Numbers were
measured on one 10-core Apple laptop with other programs running.

## Goal and status

Check complete Lean exports in Blood with the same verdicts as the official
kernel, as fast as the best Rust kernels. There is no `GOALS.md` in the
repository or its history, so the target is "Remaining work" in `design.md`.

`blean native FILE.ndjson` uses this kernel. On the 492 small Arena cases it
gets all 492 right at one and at eight workers. It accepts every large
export tried, from Lean 4.34.0-rc2 to 4.38.0-rc1. On x86 Linux commit
`44c757f` ran the Arena's full set with its own tool: all 501 scored cases
right, none declined. With eight workers on a shared virtual machine Mathlib
took 29.9 s and 12.4 GB, `cslib` 10.8 s and `navier-stokes-euler` 8.5 s.
Seconds on an Apple M-series Mac with eight
workers, including reading the file:

| Export | Declarations | BLean, `make pgo` | Gruszka |
|---|---:|---:|---:|
| Init 4.38.0-rc1 | 69,956 | 0.44 | 0.61 |
| con-leche | 48,612 | 0.86 | 1.11 |
| Cedar | 151,772 | 1.14 | 1.40 |
| Std | 123,818 | 0.84 | 1.05 |
| Mathlib | 838,926 | 9.60 | 10.87 |

Each is the best of three runs on a busy machine, with the two programs run in
turn, at commit `0c3bbe3`. `make pgo` tunes the build with a profile of Init.
The Arena's build (`tools/arena-build.sh`) trains on the first 1,738
declarations of Init. Gruszka is its own release build, which uses link-time
optimization and no profile; it has not been tried with one.

BLean took less time on all five, by 12% on Mathlib and 19% to 28% on the
others. It still executes more instructions, 498 billion against 405 billion
on Mathlib, and the Arena ranks by instructions. On Mathlib it also uses more
memory, 5.5 GB against 4.8 GB; on the other four it uses slightly less.

The reference for every rule is the C++ kernel of Lean 4.38.0-rc1. Exports in
format 3.1 use the 4.37 rules where the two differ.

## 0. Two kernels

- `Checker` is the reference. It substitutes terms, follows the C++ code rule
  by rule, and forgets everything between declarations. Sections 1 to 6
  describe it.
- `Machine` is the fast kernel. It evaluates with closures and keeps what it
  learns. Section 11 describes it.

The fast kernel is only ever asked to accept a definition, theorem, opaque or
axiom. Whatever it rejects, cannot finish or does not support is left for the
reference, whose answer stands. Inductive blocks, quotients and the admission
of native operations always use the reference.

So a mistake in the fast kernel that makes it say no costs time. A mistake
that makes it say yes is a soundness bug, and both kernels have to be trusted
for that. None of the files in the table needs the reference as a fallback.

## 1. Terms

`store.blood` holds what the file declares and is read-only while checking.
Names of bound variables and binder annotations are not stored. A term is a
32-byte row: the node, which variables it uses, its loose-variable bound,
whether it is shared, and its size if no reduction can start in it.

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

## 7. Reading and scheduling

The file is read in chunks (section 10). `load_fast.blood` accepts only what lean4export
writes: its exact spacing and key order, with ids counting up. Chunks of 2 MiB
are parsed in parallel, at most four per worker ahead of the one being joined.
Then one thread adds levels and declarations in file order, another indexes the
names, and another builds the term rows. Each kind of id has one owner. The
joining thread takes only the header, at the first byte, levels and
declarations. Any other record in an unusual form sends the whole file to
`load.blood`, which reads it on one thread, accepts keys in any order, and
rejects unknown or repeated keys, bad UTF-8, lone surrogates, forward
references and duplicate ids. Unused metadata may repeat. A second `format` is
declined.

This rule was missing at first, and an ill-typed definition was accepted
because a term with swapped keys got the id of another one (`ASTRA-REVIEW2.md`).
`graph_difference` now compares what the two readers build: names, levels,
terms, declarations, blocks and task order. `BLEAN_COMPARE_READERS=1` runs it.
They agree on Init, Std, Cedar, con-leche, all of Mathlib, and every small
case that the fast reader takes.

Checking has two passes. In the first, the fast kernel normally takes
consecutive runs in file order. Each worker claims a run with one atomic
increment. The length is set once per file to the task count divided by
four times the requested worker count, rounded down and clamped to 1–128.
At eight workers, 96 tasks give runs of three and 4,096 give runs of 128.

For parallel checks of at least 8,192 tasks, the first pass groups nearby
names into 8 to 64 segments if task indices fit in 32 bits and there are
at most 16 names per task. Each segment keeps file order. Workers take
four tasks at a time from their segment and help finish the others once
all segments have owners. A worker going back to an earlier declaration
starts a fresh session.

In the second pass, the file is read again with an index
and the reference checks what was left, in file order. If the first pass used
the fast reader, the two graphs are compared first, and if they differ
everything is checked again. The earliest failure
is the verdict. If the first pass wastes much work on failures, the file is
probably wrong, and everything not yet checked goes to the second pass.

Workers are OS threads with 2 GiB of reserved stack. Blood 0.0.23 is the
minimum version. It fixes a miscompile of triangular pair loops, a pattern
this code uses.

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
| Read large files in parallel | Done. Mathlib takes 1.9 s. |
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
| Test that delays the first chunk | Not done. The bound follows from how turns are given out. |
| Levels with more than 128 parameters in the reference | Not done, declined |
| `discarded-argument-chain` | Fixed. Once comparing arguments goes too deep, unfolding comes first for the rest of the declaration. |
| 2 GiB stacks | Open |

## 10. Size on Mathlib

Mathlib has 113,031,998 terms, 3.6 GB at 32 bytes each. The peak is 5.5 GB. The
rest is names, declarations, parsing buffers and the workers' tables.

Its 4.8 million names are found through a table of ids that compares with the
names themselves. A map with the names as keys held each of them twice, which
took 250 MB more.

The export is read in chunks of 2 MiB into a buffer per parser and never held
whole. Mapping it instead made its pages count as BLean's memory, 12.5 GB on
Mathlib instead of 5.8 GB, and took twice as long to read Std. Only the strict
reader still maps the file.

Numbers are read eight digits at a time and fixed words eight bytes at a time.
Uses of terms from earlier chunks are passed on at most twice for each term,
through a small table of the last ones, where they were sorted before. Together
these took a third of the instructions off loading Mathlib, 136 to 88 billion.

## 11. The fast kernel

**Values.** A closure pairs a stored term with an environment of just the
variables that term uses. Values and environments are interned. An
application is one head and one interned list of arguments. Arguments of up to
1,000 nodes that cannot reduce are built at once, and the others wait
unevaluated. The limit was 12 at first, and then 100. Building more of them lets
equal arguments have equal ids, and their values can be checked (below). Each
step saved 4% of the instructions or cycles on Mathlib. The
head is the first cell of the interned list, so finding the list finds the
application.

A variable applied to arguments used to wait as well, in case it stands for a
function. While checking it seldom does, so the worker looks: if its value is
another variable, a constant or an application, nothing can reduce at that head,
and the application is built now. Each row says whether its term is plain apart
from such heads. This took 1.2% of the instructions and 2% of the cycles off
Mathlib.

An environment lists the variables its term uses, in order. The term's mask
gives those below index 63. For the others the worker works out a list per
term. Copying all variables in scope instead took 80 million cells in one
con-leche declaration.

**Sessions.** A worker forgets what it learned once it has 30,000 values, so
that its tables fit in cache. But a value that mentions no variable is closed: it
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
cuts two stacks back to where they were, and nothing else on the machine may hold
what the given-up work left. A list of universe levels once did, in a version that
was never published, and a wrong definition passed (`tests/test_nested.py`).

**Universe parameters** are numbered by position, so facts about one
declaration's parameters hold for the next one's.

**Variables.** Each value has a rank, the highest rank of the variables it
mentions, or zero. A variable for a new binder is named by its type and by a
rank just above both that type and every value the binder's body can mention.
Two consequences follow:

- It is fresh. A value cannot mention a variable that ranks above it, and
  neither can the types of its variables. Evaluation and inference add none.
- Opening the same binder again gives the same variable, so earlier results
  are found again. On one Mathlib declaration this cut the time from 92 s to
  4 s.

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

Values known to be equal form sets (union-find), as in Lean's kernel. A
successful comparison joins two sets, and so does a reduction or an unfolding, so
that two values with a common reduct are equal at once. This replaced a table of
equal pairs and took 1.3% of the instructions and 3% of the cycles off Mathlib.
Failed argument lists are still remembered by id and not by set: they say
something about those arguments and nothing about the values.

Arithmetic on literals usually comes before unfolding, but a summand can take
long to evaluate when the two sums are equal term by term. So an operation gets
2,000 steps in a comparison. If that is too few, the worker first tries to decide
the pair by unfolding, passing over such operations, for at most 50,000 steps. It
trusts only a "yes" from that attempt and records no "no". The Arena's
`unfold-before-literal` went from 5.7 seconds to 4 ms, and the libraries cost the
same as before.

**Unfolding by cases** (`value_cases.blood`). A match unfolds to a `casesOn`,
that to a recursor, and its rule to one case applied to a constructor's fields.
When the value looked at is a constructor, the worker binds the fields and goes
on in that case, and builds nothing in between. The shapes are read from the
definition and the recursor's rules, never from names. Rule K, families that
may be propositions, and values that are not constructors take the usual path.
This cut 13% of the cycles on Init and 2% on Mathlib.

A shared application also remembers its last value with the variables it had
then, so evaluating it again needs no environment.
Each application's row holds its number of arguments, so its head is found on
the one walk that evaluates them. Applications with 6 to 16 variables have a small table of their own, since
wider entries for all cost more in cache misses than they saved. This took 6%
of the instructions off Mathlib. The types of terms with up to 5 variables are
looked up the same way.

Evaluating an application is the operation done most, 400 million times on
Mathlib. It handles variables, plain applications and constant heads itself, and
looks up its environment once for all variables it reads. This and the same
care in `verify` and `whnf` took 8% of the instructions off Mathlib.

**Checking.** A lambda is checked against a function type binder by binder, so
its body is inferred once.

Checking a term and then evaluating it would evaluate every nested argument once
per level above it. So an argument in which no reduction can start is evaluated
first, and then its value is checked (`verify`). That value is the term itself
with values in place of variables, and its parts are values already. A value
found checked is marked, so it is not checked again wherever it turns up. Terms
with a reduction in them are still checked as terms, because evaluating them
could drop a part that is wrong. This took 7% of the instructions and of the
cycles off Mathlib.

Terms often share the start of an application, as in `f a b c` and `f a b d`.
After checking an argument, the worker stores where the function's type stands,
under the application so far and its environment. The next application with the
same start, in the same environment, goes on from there. The term and
environment fix every value involved, so this is the same kind of fact as a
stored type. It skips about a quarter of the argument checks on Mathlib.

The type wanted for an argument is first compared with the type found without
building it (`stands`). A yes needs the same heads, arguments, universe levels
and environments that building it would give. A no only means it is built.
This settled 52% of the arguments on Mathlib. Sorts, a further 28%, were added
after that count.

**Limits.** Each declaration gets 100 million steps. The largest on Mathlib
takes 37 million, nearly all of them charged for large numbers. Long environments and large numbers are charged by size, and
so is storing a number: counting down from a huge one used to fill the memory.
More than 128 universe parameters are left
to the reference.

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

Stock Lean 4.37.1 was also run on 550 small exports of format 3.1 and on 3,000
randomly changed ones. Every difference is one of section 8, comes from the missing
recursors, or is a false definition of an operation on numbers, which stock Lean
trusts and BLean rejects.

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
  cache. For the same reason a table that one large declaration grew starts
  small again in the next session.
- Sharing checked closed terms between workers. Checking them again takes
  about 1% of the steps on Mathlib, so this was measured and not built.
- Term rows of 16, 20 or 24 bytes instead of 32. The 24-byte row saves 0.9 GB
  on Mathlib but takes 2% longer, because its facts must be unpacked.
- Remembering the last delayed value of a term, as is done for evaluated ones.
- Building applications and environments from an argument's value when it is
  already known.
- Comparing two closures of one term by their variables first. It saved 1%,
  which is not worth another way to say yes.
- Keeping each table's keys next to its values.
- `--opt 3`, which changed nothing. Link-time optimization did not help at first
  either. Later its thin form took 5% off, and the build uses it.
- Runs of tasks that start long and shrink. Expensive declarations stand
  together in Std, and one worker got them all. Fixed runs of 128 instead of 32
  save 3% of the cycles on Mathlib.
- Keeping terms that are used only once. Larger tables of recent values did not
  help at first either, and saved 0.7% once evaluation had become cheaper.
- Finding a structure's field without evaluating the structure's other fields.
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
  variables, as [Diesis](https://github.com/michaelreaton/Diesis) and lojok do.
  Checking Mathlib takes about a tenth less time then. But the matches are spread over
  all 108 million open terms, and finding them takes 10 seconds on one core and
  more memory. Looking only near a declaration, only in types and definitions, or
  only when a worker needs it loses the gain.
- Unfolding one side to the end when the other cannot unfold. It saves 1% in a
  plain build and nothing in a tuned one.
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
- Tables of fixed size inside the machine, whose bounds the compiler can see, and
  looking up an environment once per application. At most 0.4%.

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
whole kernel, and a proof checker should keep them.

Reading Mathlib takes 1.6 of the 9.5 seconds. The parsers wait half of that for
the one thread that builds the rows. Only 1% of the rows can be finished within
their own chunk, because terms refer to earlier ones all over the file, so that
work cannot simply move to the parsers.

On Mathlib two thirds of the steps are comparisons, but only 7% of those
repeat an earlier one of the same worker. Declarations that take over 20 ms
are 5% of the time, so the cost lies in ordinary small ones. Of the
applications built, 63% give a value that already exists.

Before scheduling by name, the workers finished within 30 ms of each
other on Mathlib and serial setup took 1 ms. On short exports a single
run of 128 tasks could leave every other worker idle.

Counted on Init before unfolding by cases, half of the unfoldings repeated work
from an earlier session. Keeping more values avoids that but costs as much in
cache misses, so making fewer values per step is what pays.
