# 6. A perfectly good answer to a bad question

Suppose you employ a function whose only job is to tell you a type. It takes a natural number and always answers `Nat`.

```lean
def pick (_ : Nat) : Type := Nat
```

Here are two possible domains for an identity function.

```text
pick 0
pick Nat
```

The first is fine. The second supplies the type of natural numbers in the place reserved for a number. Reduce the body of `pick` first and that difference disappears without a trace.

A well-behaved elaborator will not let us manufacture the second application. This is the great convenience and the great liability of testing a kernel only on the output of a well-behaved elaborator. We constructed the application in the exported graph. We gave the identity function the apparent type `Nat → Nat`. We asked whether the binder was valid.

```sh
python3 guide/lab/replay.py --official
./blean native build/guide-tests/pick-37.ndjson
./blean native build/guide-tests/dropped-37.ndjson
```

The positive control succeeds. The second file is rejected at `probe`. Both results hold for the corresponding `38` files. In the table of all the lab runs, look at the name of the failed declaration as well as its status. If `pick` itself had failed, we would have learnt nothing about checking a domain.

[The full domain tests](https://github.com/querygraph/blean/blob/beabaa8/tests/test_domains.py) also put the bad argument inside an equation, beside a bound variable and under another application. They put it in the declared type as well as the binder of the value. There are controls for a well-formed equation and for a well-formed type at the wrong universe.

## Why the universe matters

It is very convenient to have a type whose inhabitants are types. In Lean this is a whole family of sorts. `Prop` abbreviates `Sort 0`. `Type` abbreviates `Sort 1`. The type of `Type` is `Type 1`, which abbreviates `Sort 2`. Moving one step here has the rather serious effect we saw in the eight-line file.

A dependent function type is often written with a capital Greek pi. The rule for its universe is a particularly economical little program. Suppose the domain lives in `Sort u` and, under its binder, the result type lives in `Sort v`. Then the function type lives in `Sort (imax u v)`.

| `u` | `v` | `max u v` | `imax u v` |
| ---: | ---: | ---: | ---: |
| 3 | 0 | 3 | 0 |
| 3 | 1 | 3 | 3 |
| 1 | 4 | 4 | 4 |
| 0 | 0 | 0 | 0 |

If the result is a proposition, quantifying over a large type still gives a proposition. This is the impredicativity of `Prop`. It lets us express a proposition about all types at some high universe without hauling the proposition up there too. For a nonzero result level the ordinary maximum does the work.

This table is easy when both levels are known. Now let `v` be a variable. Your checker could postpone the computation until somebody tells you the value of `v`. It would then have trouble comparing two polymorphic declarations that must agree for all values of `v`. BLean needed a way to compare whole functions of the level parameters.

## The small algebra in Blood

[`kernel/level.blood`](https://github.com/querygraph/blean/blob/beabaa8/kernel/level.blood) keeps a maximum of elementary contributions. A contribution can be a constant or a parameter plus an offset. A set of parameters acts as a guard. They must all be positive for the contribution to count. Otherwise it contributes zero.

For example, `imax 3 v` has the contribution of `v` itself, and the constant 3 guarded by the condition that `v` is positive. At `v = 0` both contribute zero. At `v = 1` they give one and three. The maximum is three. At `v = 7` the second contribution is still three, and the first wins.

Now take the successor. Adding one to the active contributions works except when every contribution was switched off. We still owe the successor of zero. The unconditional contribution one is what keeps us honest.

To form an `imax`, the checker can gate each contribution on the left by the alternatives that make the right positive. To compare levels it drops contributions that cannot change the maximum. A larger constant available under weaker conditions can cover a smaller one. For a parameter, imagine turning it up above every competing offset and switching off every parameter outside its guard. One suddenly sees which of the other terms could possibly cover it.

Sort what remains and intern it. Two expressions that simplify to the same form have one id. Interning means looking up a value by its contents and using a previously assigned id when the contents agree.

Astra tried four rounds of building levels from zero and parameters at the two ends of the reference representation, numbered 0 and 127. There were 434 distinct forms. Direct calculation on each of 49 assignments, with both parameters ranging from zero to six, agreed with the representation. This was a check on the implementation. The argument for all parameter assignments has to come from the algebra.

The machine also remembers answers to `imax`. Be careful what those small integer keys mean. A cached answer calculated in one file is meaningless in another file whose parameter table happens to use the same numbers.

## Building a datatype twice

When a program declares a new inductive type it is also asking for ways to reason by cases and to compute with its constructors. In an export the producer can tell us a great deal about these rules. How much of it should we believe?

Consider a two-way choice.

```lean
inductive Berth where
  | port
  | starboard

def opposite : Berth → Berth
  | .port => .starboard
  | .starboard => .port
```

A recursor for this type lets a consumer give a motive, a case for `port` and a case for `starboard`. Apply it to `port` and it must pick the first case. In a dependent use the type of that case itself mentions `port`. The computation rule is important enough that we cannot simply accept whatever rule the writer sent us for that name.

This was one of the first points of disagreement in the design review. An attractive plan was to validate pieces of the supplied information as we went. [The first review](https://github.com/querygraph/blean/blob/beabaa8/ASTRA-REVIEW1.md) argued for an independent reconstruction. The implementation in [`induct.blood`](https://github.com/querygraph/blean/blob/beabaa8/kernel/induct.blood) now derives a block from its family and constructor information and checks the supplied recursors against what it builds.

For a more demanding example picture a family of vectors indexed by length. The element type is a parameter shared through recursive occurrences. The length is an index and changes in a constructor that adds an element. Switching the element type at a recursive occurrence cannot be excused as a change to the length. Nor can a field accept a function that consumes the very family in a position forbidden by strict positivity. When handling mutual or nested definitions, these checks concern the block as a whole.

The checker opens the binders with fresh locals. It checks the family signatures, the common parameters and the kinds of occurrences in the fields. It verifies that a constructor really returns the family at permitted arguments. It has to check universes as well. For nested occurrences it can use auxiliary families and restore the original form before comparing what the export supplied.

There are moments in this process when the family must be available as a type, yet the new constructors or the rules for reducing a recursor must not be available for proving that very block good. Think of issuing a ticket and using it as evidence of payment in the same transaction. The order matters.

## A mistake in the review

Astra originally pushed for a strict correspondence that included binder annotations. Then the team tried changing such an annotation in a supplied recursor type. Official Lean 4.38 accepted it. In another specimen a redundant let in a rule, which a human might call mere spelling, was rejected. For these comparisons one distinction could be erased and the other had to be kept.

That correction is in the project's response to its reviews. It was a useful exercise in taking the reference implementation seriously enough to let it overrule the reviewer. The work on nested occurrences still has a qualification. Families that differ only in binder annotations may get merged in BLean in a context where that release of Lean keeps them apart. A valid block could be refused.

## How much can the faster machine do?

A great deal of the work on a block is ordinary type checking. Opus tried a division of labour. In two runs apiece on our Mac with two workers, the average for checking all of Mathlib went from 273.6 billion instructions to 262.7 billion.

In the later Blood 0.0.25 tree, first let the fast machine check the types in the block. Give it the visibility appropriate for the family types, constructor types and recursor types in turn. Record a successful result for those checks only. The reference algorithm still has to derive the block and verify its rules. If the shortcut cannot establish the types, the reference path can perform the complete job.

We changed individual terms in all three kinds of type, including terms whose reduction would have concealed a bad argument. One of the most revealing tests is the little `pick Nat` from the beginning of the chapter. If that case ever starts to pass, the fact that the whole library still passes should be of very little comfort.

We tested the tests. Opus deliberately made the block checker mishandle positivity, the result of a constructor, the universe of a field and the number of fields. Thirty examples missed all four mistakes. Other exports caught them. Opus added twelve more examples to [the small suite](https://github.com/querygraph/blean/blob/dc7cb61/tests/test_blocks.py). Now the suite catches each mistake.

The 42 examples are run in each of two file formats. One gives us a historical boundary. A parameter of a nested occurrence mentions an earlier constructor of the same type. Lean 4.37 allows it. Lean 4.38.0-rc1 and BLean refuse it. Look for `constructor-in-key` in the tests. The special case is right there where the assertions are made.

A rule for computation also comes with an ordinary-looking name such as `Nat.add`. Anyone can write a name into a file. The next question is how a checker earns the right to believe that it means addition.
