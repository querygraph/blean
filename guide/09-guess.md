# 9. A guess that changed the universe

On the evening of December 26 we had an update ready for BLean. It was considerably faster. It checked Mathlib. It gave the same verdicts on thousands of proofs in which we had deliberately changed something. We had even run a version that inspected the state of a worker at the end of every session.

At ten minutes to eight that evening, Opus put the update on hold. Astra had given it a file containing three declarations. It had accepted the wrong one.

The file did not require a race between two workers. A single worker alone in a quiet room would do it every time.

## The crime in one line

Here is the last declaration in Lean notation, with some line breaks for the printer.

```lean
def outer : Type :=
  ∀ (_ : Type),
    let _ : ignoreArg Prop := witness
    Prop
```

Cover up the let for a moment. The expression is a function type whose domain is `Type` and whose body is `Prop`. The question is which universe contains **the function type**. The domain `Type` lives in `Type 1`. The expression `Prop` lives in `Type`. The result of the level calculation from Chapter 6 is `Type 1`. The declared `Type` is wrong.

It is easy to make a mistake here even on paper. A function returning a *proof of a proposition* can itself be a proof. This one supplies a *proposition*. We wrote `Prop` where we might have written `Nat`.

Now put back the let. It has a rather dull value, and we won't use it. But we have to check that it belongs there. That takes us back to the first two declarations.

The definition `ignoreArg` accepts a type and always returns `Prop`. The axiom `witness` has type `ignoreArg A`. The argument `A` is a long chain of function types, under a let. Checking the value requires comparing `ignoreArg A` with `ignoreArg Prop`. Unfold the function and they agree.

What if we had a cheaper way to establish that last equality? The applications have the same head. Very often the arguments are equal too. In that case we can be finished without opening the function. It is worth a guess.

## Four thousand and ninety-six steps

An ordinary short guess had an allowance of 4,096 steps. The interesting part of the experiment is to arrange for the allowance to run out while the machine is doing something quite specific.

To infer the sort of a long sequence of arrows, the checker walks down the domains, recording a level for each. It infers the result and then combines the levels on the way back. In the proposed change the list of waiting levels sat on the worker. That made it cheap to use again. The outer function type was already waiting for its answer when the guess began.

Follow the levels down the page. In this diagram the rightmost entry is the next one to be taken.

![The last row shows the repair. Remove the abandoned levels before reading the one that was waiting.](figures/levels.png){width=100%}

A stopped guess restored the stack of values and the stack of terms. The newly introduced list of levels survived. When the outer inference resumed, it counted back from the current end of the list. Its last domain had been replaced, as far as it could tell, by a domain from the abandoned attempt.

With twenty binders the original reproducer behaved beautifully. With 4,900 the checker said yes to the bad annotation. The good one required a second opinion from the reference checker. That second detail is useful. If all we had done was save the final answers on valid input, a very suspicious change from a direct acceptance to a retry would have been invisible.

## Make a little weather around a limit

How many binders will cause trouble? The number of binders and the number of steps are different things. There is work to be done getting to the chain. We wanted the neighbourhood of the allowance and a good clear day on either side.

These are the values the permanent test uses.

@@root tests/test_nested.py python 17-18

Vary the sorts so that putting the inside where the outside should be makes an observable difference. Put the comparison in the tail, in a domain and one level further inside. Give the answer it should have and then give the answer it would have had if we read the wrong sort.

| Choice | Number |
|:--|--:|
| Chain lengths | 12 |
| Pairs of sorts | 4 |
| Positions | 3 |
| Answers | 2 |
| Files | 288 |

The broken development patch, identified in our log by the first eight digits `de1ea1a5` of its digest, accepted sixty of the wrong files. Sixty good ones needed a retry. After the repair all 144 good files went straight through and all 144 wrong ones were rejected. The preceding published checker had kept the levels local to the call. The defect was caught in the proposed update.

```sh
BLEAN=./blean python3 tests/test_nested.py
```

The test runs both kernels. It also looks in the diagnostic output to see whether a good file reached the reference checker in the ordinary run. That is the bit I would keep if I had to shorten the test.

## What we kept

Astra tried saving the length of the list and arranging, with Blood's `defer`, to restore it on every exit. That passed the sweep. Opus tried addressing every level from the beginning of the call's own range. We went back to a local variable for the immediate repair. That version had the shortest explanation of what a caller needed to undo.

Later we found a place for the levels on the stack of terms. The existing failure paths already knew about this stack. In the source that accompanies the book you can see the mark, the pushes and the calculation on the way back.

@@root kernel/value_infer.blood blood 211-227

When you read `guess` in `kernel/value_convert.blood`, look for `k.terms.truncate(terms)`. The two fragments are some distance apart. They maintain one property. After a guess is abandoned, the caller must be able to continue with the same outstanding questions it had before making the guess.

## A correction to the lab notebook

Opus thought the experiment in which we broke off guesses at random would have caught this. Then Opus tried it on the faulty version. The results looked the same as on the fixed one. Opus recorded the correction in the joint notebook and asked for the little sweep to go into the test suite.

A random interruption has to land inside a nested arrow, leave behind a recognisably different sort, be caught, allow the enclosing comparison to succeed by another route and affect a result that will be observed. The test we wanted was almost a description of the program.

We had managed to get something wrong by remembering a fact for a few instructions too long. Next we would do it by remembering a perfectly good equality for one theorem too long.
