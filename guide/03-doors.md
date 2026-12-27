# 3. Two doors into Lean

A user writes `by intro p`. A kernel receives a function. A considerable part of a Lean implementation lies between those two events.

It is easy to overlook the work in that interval. A tactic looks like an imperative program, a proof looks like mathematics, and a function looks like something to run. In a proof checker they can be three views of the same object.

Here is our second file, `guide/lab/Passage.lean`.

@@source lab/Passage.lean lean

You can read it without any special vocabulary. The gate turns a ticket for `P` into one for `Q`. The ferry requires a `Q` to supply an `R`. The passenger arrives with `P`. The composition works for any three propositions and any gate and ferry meeting those descriptions.

```sh
./blean native guide/lab/Passage.lean
./blean export guide/lab/Passage.lean > build/passage.ndjson
./blean native -j 2 build/passage.ndjson
```

The source pass reports two declarations and 35 terms in this version. The export pass reports two declarations. Where did the terms go? They are the material out of which the declarations were built.

## A tactic with a very small job

At `intro p` the expected type is `P → R`. A way to construct a result of that type is to introduce a parameter `p : P` and construct an `R` in the enlarged context. The `exact` line supplies that result. In a pretty-printed term, the part corresponding to the two tactic lines could look like this.

```lean
fun (p : P) => ferry (useTicket P Q gate p)
```

The receiving kernel need never run either tactic. It sees binders and applications. This division of work makes it possible to check a theorem produced by a search program without knowing how to perform the search.

There is a condition on this agreeable arrangement. The exported theorem has to be the theorem we wanted. Suppose a front end mistranslates the statement, produces an impeccable proof of the weaker statement and exports them together. Rechecking the pair offers no assurance about the missing condition. For this reason our first comparison with stock Lean went beyond checking for two zero exit statuses.

## Making two translators agree

Look at [`tools/oracle.py`](https://github.com/querygraph/blean/blob/beabaa8/tools/oracle.py). It takes the little examples in `examples/`, has BLean export them, compiles the originals with the chosen Lean, asks `leanexport` for the named declarations with their dependencies and uses Susz to compare the kernel contents, including the bodies of proofs. It also checks the declaration names and order in BLean's output. Lean's own `leanchecker` replays BLean's file. Both BLean paths run on both files.

Why bother comparing a proof's body if it is a proof? Two valid proofs might be interchangeable for a use in mathematics. Here we want to know whether our translator represented the term it was given. Dropping a let, inserting an assumption or changing the term that a name denotes is interesting even when our poor choice of example prevents the change from affecting its truth.

Comparing raw JSON would be too fussy. A name component may appear at another index, and a writer can share a node its neighbour repeats. In a run of `examples/Assumptions.lean`, Susz counted six names in one graph and five in the other. Each had two levels and nine expressions. The kernel comparison passed. The bytes differed for a reason outside the question we had asked.

In a checkout with the tools installed, try both of these.

```sh
make oracle
make oracle-next
```

The first uses the Lean toolchain pinned by the project. The second selects 4.38.0-rc1. The flag `--kernel` in the Susz command is a good detail to look up before extending the examples. Decide what needs to be identical before choosing the tool to compare it.

## A binder moves under another binder

The simplest source bug I know how to explain starts with a courtesy. To save the user typing the same domain twice, a parser accepts a pair of variables in a single binder.

```lean
def lastOne (α : Type) (x y : α) : α := y
```

The parser has already looked up `α` when it gets to the end of `(x y : α)`. Its distance at that point, before introducing either variable, is zero. The type of `x` is thus represented by a reference to slot zero. A tempting implementation stores the very same term as the type of `y`.

After introducing `x`, slot zero holds `x`. The type lives one slot farther away.

The operation of increasing a free index when going under a new binder is called *lifting*. If the shared domain itself contains a binder, its own bound references stay where they are. Only references reaching out of that domain move. The parser keeps a cutoff as it descends. When it enters a binder body the cutoff goes up. A term that mentions nothing at or beyond that cutoff is left alone. The implementation can often see that from a number it recorded when building the term.

Try replacing the common type by a dependent function type, for instance `(f g : ∀ x : α, β x)`. The reference to the inner `x` in `β x` stays at zero. Both `β` and `α` know about the newly inserted `f`. A parser that adds one to *every* index is just as dangerous as the one that adds nothing.

BLean has a specimen you can run with no imports.

@@root examples/Core.lean lean 30

## The first machine

When checking a function application, we have to get from the type of a function to the type of the result. A dependent function can make this a real computation.

@@root examples/Core.lean lean 7-9

The parameter `β` is a family of types indexed by elements of `α`. The value `f x` should have type `β x`. Change `x` and the result type may change with it. We can literally walk over the codomain and substitute `x` wherever the old binder was used. We can also keep the codomain and a little instruction about what to do when a variable is read.

BLean's source checker takes the latter route. A closure consists of a body and the values available to it. Applying it extends the environment by one binding. If the evaluator sees a variable, that binding is waiting for it. If a function is an unknown parameter, applying it leaves an application to be compared later. In the literature such a stuck term with a head that will not compute further is called a *neutral*.

This technique is part of normalization by evaluation. You already use the idea whenever you calculate enough of two expressions to tell whether they agree. For a function you may have to give both sides the same fresh argument. A fresh argument has a distinct identity, even if ten others have exactly the same type. Otherwise the kernel could confuse the first and second elements of a pair of inputs.

Now an exception that looks as if it might ruin that rule. Lean treats proofs of the same proposition as interchangeable. Here is an example from the same file.

@@root examples/Core.lean lean 21

The result follows because `x` and `y` are proofs of `P`. Change `P : Prop` to `P : Type`. Now `x` and `y` may be different pieces of data and there is no reason why the family `F` should give them the same property. Run into this example in the wild and the word *same* will start to look expensive. The [design notes](https://github.com/querygraph/blean/blob/beabaa8/docs/kernel-design.md) record one Mathlib run in which the checker worked out types 6.6 million times to see whether two applications were proofs of the same proposition. It found 70,000 proofs.

## What to send through each door

The front end starts with an empty environment. It has explicit binders, simple numerical universes, typed functions, local lets, definitions, theorems, axioms and opaques. The little fragment of tactic syntax above is a good fit. General typeclass search, a Lake workspace or a new inductive family belongs on the other side of the boundary.

When we prove something with `omega` in the ferry lab, stock Lean will run that tactic. BLean will see the result in an export. Running `blean native Ferry.lean` on the same file would be an interesting test of the limits of our source language. It would tell us very little about our ability to check the proof.

The command named `check` deserves its own place on the map. It can ask Gruszka to check an existing export, or run the Blood source checker and pass an export to Gruszka. To ask the export kernel we wrote, use `native`. Put the verb, the suffix of the file and the identity of the executable in every lab record. Otherwise the easiest way to set a record for Blood might be to time a Rust program.
