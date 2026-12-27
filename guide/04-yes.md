# 4. Who gets to say yes?

Here is a file both BLean and the official Lean checker accepted.

@@source lab/Granted.lean lean

Once you have accepted the first line you can prove any proposition you like. We could publish a long list of impressive statements proved by `granted`. They would all be equally good. What should a proof checker do with a file like this?

It should say that the second declaration checks in the environment established by the first. A separate decision has to be made about the first declaration. Axioms are part of the premises of the exercise. Treating the list of premises as an incidental detail is a remarkably easy way to put a lovely green badge on a useless result.

Run `./blean export guide/lab/Granted.lean`. Look for `axiom` and `thm`. Now run it on `Ticket.lean`. A consumer who wants to exclude new assumptions has a question to ask *in addition to* whether the types check. For real libraries even that question takes care. A baseline of permitted declarations and a dependency walk from the particular theorem are far more informative than a count of every axiom in a file.

## The smallest trusted operation

Read a theorem record backwards. It contains an expression offered as a proof and an expression offered as its type. A small kernel has to establish that the type itself is meaningful and that the proof has that type in the permitted context.

Take `f x`. Suppose `f` has type `(a : A) → B a`. The checker must have a reason to believe `x : A`. It can then say the type of the application is `B x`. A quick way of *guessing* the result type is to read the function's type and substitute `x` for `a`. That calculation alone never establishes the premise about `x`.

That distinction sounds too elementary to need repeating. It is the reason the code has separate information for types inferred and terms checked. It is also the reason for a test added to the project while we were writing the book. A function can ignore its argument and always return a perfectly good type. Ask it the wrong question and it will still return that type. Chapter 6 gives you such a function.

The other indispensable operation is *conversion*. The type we find need not be spelled like the type we expected. Imagine a definition `holds P := P` and a proof of `P` offered where `holds P` is required. Unfold `holds` and the two sides agree. The kernel calls this definitional equality. One can use it without supplying a separate proof of equality.

This is a different question from asking for a term of type `Eq a b`. That term may be a long mathematical argument. A checker cannot pause every time the spelling differs and attempt to discover such an argument. It has specific rules of computation and comparison.

## How much computation?

A type checker presented with a function may have to do some work to see that it is a function. Expand a definition. Substitute an argument into a lambda. Select a field of a constructor. Stop when the outer shape is exposed. This is *weak head normal form*. The arguments can still contain computations we have not touched.

A price list is a useful analogy. If you want to know whether the seller takes dollars or euros, you may have to open the envelope. There is seldom any reason to add up all the prices.

Two constants may be the very same constant applied to slightly different arguments. Compare the arguments first and an enormous pair of definitions might never need unfolding. If the arguments differ, perhaps the definition discards the offending one. Unfold it and try again. Precisely how one orders those attempts affects both cost and, for a few difficult examples, agreement with the particular release of Lean being reproduced.

## Two implementations on one graph

In the export checker, the simpler of our two implementations is called `Checker`. It gives a worker a private supply of fresh terms. It substitutes a term into a body. A reference to the input graph has a different range of ids from a reference to the worker's new terms. Repeated structures are interned, so that looking up an identical term can give back the same id. At a declaration boundary the reference checker starts again.

The faster implementation, `Machine`, tries to keep a calculation in the world of values. Often it need never write the term that a substitution would have built. A lambda with an environment can wait until somebody supplies the next argument. A value already known to have passed a check may be reused under carefully specified circumstances. Keeping that knowledge across declarations is the origin of several of our best results and our worst scares.

Do not confuse this `Machine` in the `blean.kernel` namespace with the smaller evaluator of the source language. They share a useful idea and a name. Their inputs and their obligations are different.

| Question | Reference path | Fast path |
| --- | --- | --- |
| What happens under a binder? | Build or reuse a substituted term | Use a closure with an environment |
| What survives a declaration? | The file and its shared information | Selected facts about values as well |
| What follows an inconclusive attempt? | A further attempt or a decline | Leave work for the reference path |
| Can its own mistake admit a bad theorem? | Yes | Yes |

That last row is the point of having a table. With two independent acceptances required for everything, either path might protect the other from a false positive. BLean makes a different trade. An ordinary declaration accepted on the fast path is done. The reference implementation lets us design bolder shortcuts that can gracefully give up.

## Read the dispatch, then read the trace

In [the version used for the first lab](https://github.com/querygraph/blean/blob/beabaa8/kernel/check.blood), the function named `accepts` decides whether the fast evaluator can handle a task. A worker can call the reference checker *within the first pass*. An inductive block, for example, receives special treatment even on a file that ultimately reports zero tasks left. The later performance tree also lets the fast evaluator help with some types in these blocks.

The work still unresolved at the end of the first pass goes on a list. Sort that list into file order. Read the file strictly. If the first pass used the parallel reader, make sure its reading agrees with the strict graph before relying on what was already checked. If the readings differ, ask the reference implementation to check everything. If the readings agree, ask it about the outstanding tasks.

Here is the trace for the wrong ticket, with timings left out.

```text
read in parallel
fast kernel: 1 tasks, 1 left
ticket: value has the wrong type
read the strict way
reference kernel: 1 tasks
blean: ticket: value has the wrong type
```

Can this path protect us against a reader that misreads a bad theorem as a valid one? Think about the list when the fast evaluator likes *everything*. It is empty. There is no second reading for the ordinary successful case. We will have to test the readers independently.

To force a second opinion for the entire export, including files the fast path likes, set the reference flag. BLean tests whether this variable is present. In this revision `BLEAN_REFERENCE=0` also selects the reference implementation. To go back to normal, unset it.

```sh
BLEAN_REFERENCE=1 ./blean native -j 1 build/ticket.ndjson
BLEAN_REFERENCE=1 ./blean native -j 1 build/wrong.ndjson
```

## Three answers

The executable reports success with status 0. Status 1 includes a rejected declaration or source error. Status 2 covers a declined check, a resource limit or a problem with operating the program, including bad arguments. For a valid release gate, require a successful reply to the question you actually asked. When a check cannot finish, keep that information. It is a mistake to give the user a proof of falsity because a machine ran out of resources.

The reference path itself can try a short comparison before using its larger allowance. If the short attempt runs out of work, it can restart with another order. Only a genuine answer should settle the issue. In a parallel check the first failing declaration in file order determines what the user hears. The thread that gets back first has no special standing.

Nothing about these rules makes two implementations independent of their common code. The two export kernels in Blood share, among other things, the representation of the file, arithmetic on big numbers and work on universe levels. A flaw shared there could fool both. Every inductive block goes through `Checker.check_block` in `kernel/induct.blood`. Both modes also use `kernel/admit.blood` to decide which arithmetic operations they may compute directly. For the positivity of a constructor or the admission of a primitive, switching on `BLEAN_REFERENCE` still leaves you with one implementation. We kept the official C++ kernel close and made the little examples small enough to check by hand.

Now give both versions of BLean the wrong file, through a reader that changes the question. It takes only a few lines.
