# 10. The theorem in the next seat

Astra made a change to the number of small jobs a worker picked up at once. Opus ran 1,173 files. One of them gave a different message.

That happens in a parallel checker. If two declarations are wrong, a worker near the end of a file can get there first. We had a policy about reporting the earliest one. Perhaps we needed to adjust how we collected the answers.

It was worse. By varying the number of workers we could change whether a file passed at all.

## Three little theorems

For this chapter I want you to keep two questions separate.

1. Given a proof of `A = B` and a proof of `B = C`, can I prove `A = C`?
2. If the kernel accepts a reflexivity proof at the first two steps, will it accept a reflexivity proof at the third?

The answer to the first question is yes. Compose the proofs by transitivity. The second question asks about a particular algorithm on particular inputs. It might need an intermediate term to find its way across. If you give it just the endpoints, where is it to get that term?

We managed to give one of our workers a very good memory for intermediate terms.

Consider a function `f` that accepts a proof of `0 = 0` in the natural numbers and returns a natural number. Let us build three functions of that type.

| Letter | Function |
|:--|:--|
| A | An equality recursor waiting for its final proof |
| B | `fun h => f h` |
| C | `f` |

To make A, use `Eq.rec` with motive constantly `Nat`. Start at zero with the value `f rfl`. Supply zero as the other endpoint. Leave off the proof of equality. Supplying that proof later lets the recursor compute in the comparison we are going to make.

Why should A compare with B? Open the lambda in B and give both functions the same fresh proof `h`. The equality recursor at equal endpoints can return its starting value. We are left comparing `f rfl` with `f h`. Both proofs belong to the very same proposition. Proof irrelevance helps us finish.

Why should B compare with C? This is ordinary function eta. A function that takes an argument and passes it straight on to `f` amounts to `f`.

Now take B away. The checker is looking at a partial recursor on one side and the function `f` on the other. Neither side presents a lambda for it to open. The official checker for 4.37.0 does not find the path we just took. It rejects the third reflexivity proof. The one for 4.38.0-rc1 accepts it.

## The experiment with the middle term

In `guide/lab/replay.py` the files beginning with `eq-37-` and `eq-38-` are made directly from the exports in the test suite. In this family `rfl A` means the proof obtained by applying reflexivity at A. The bridge experiment uses a function `foo` with type `(A = C) → (A = C)` and passes it `rfl B`. Checking that argument against the expected type compares each endpoint with B. This time we provide the middle term.

| File ending | Offered evidence | 4.37 | 4.38-rc1 |
|:--|:--|:--|:--|
| `chain-prefix` | The first two steps only | yes | yes |
| `chain` | Add `rfl A` for the third | no | yes |
| `bridge` | Use `foo (rfl B)` | yes | yes |
| `bad` | Reflexivity at an unrelated function | no | no |

In these files the second theorem mentions the first and the third mentions the second. The mentions are lets whose values are never needed in the body. The dependencies keep Lean's replay of the graph in the intended order. We have to be almost as careful about how the test is scheduled as we are about how the program is scheduled.

Run the lab with `--official` and you will find seven results per file. There is one from the relevant Lean release. The other six are from BLean, with both kernels at three worker counts. In the two builds we used for the book, all six follow their respective release on every row in this table. Four other pairs of eyes would be welcome on every sentence of this paragraph. It is remarkably easy to run the same checker twice by mistake.

## The most reasonable wrong data structure

When a program learns that A and B are equal, put them in a set. When it learns that B and C are equal, combine their sets. Now an equality test can often be answered by looking up the representative of each element. This is the classic use of union-find.

The concession that required some thought was that we were promising to reproduce Lean's decisions. Our sets were closing a relation under transitivity for free. The decision procedure we were matching could fail to discover that very transitivity. Whether the third theorem had the benefit of the first two depended on who had seen them.

When a run of jobs was long, the same worker usually got all three. With shorter runs they could be split. That was how an innocent change to batch size found a problem in equality.

An obvious repair was to empty the sets between declarations. Another was to undo certain joins at the boundary. Then Astra put the three steps inside **one** declaration. There is nowhere to draw that boundary. Lean had been remembering pairs. With a pair you know exactly which question you have answered.

It took some work to keep the performance of sets where we could use them. Reducing a value, or comparing values part by part using ordinary steps, can still let us join them. A step involving eta, proof irrelevance or a type with only one value deserves more care. The code calls such a result `odd`. Keep the pair. Keep track, too, of whether a more complicated comparison had to use such a pair. It would be little use to forbid joining A and C directly and then do the same thing one level up in a term.

The order in which we unfold a definition and compare its arguments matters as well. Two matching applications give us a convenient shortcut. If taking it requires one of those special steps, we need to know whether Lean would compare the arguments in that position, or whether unfolding would preserve the result. A recursor, a projection applied to another argument and a regular definition can give three quite different problems.

## There is always another wrapper

Opus asked for tests that came from the rule we meant to follow. Astra put a recursor behind an abbreviation, put a proof in a field of a structure, projected it, applied what came out to another argument, and rebuilt a structure from its projections. Further tests matched on pairs, passed through `Quot.lift` and put the result on either side of closed addition.

In the older format an accessibility proof supplied a particularly useful experiment with `Acc.rec`. The newer release restricts its motive. We also tried `And.rec`, which can eliminate into data there. The rules for structures matter again. A neutral proof of a conjunction can be treated by the eta rule for that structure. Replacing one recursor with another by name and expecting the same answer would have spoiled the test.

There was a day when 408 examples passed. Four more files then separated the fast checker from both Lean 4.37 and our reference implementation. They involved a function expecting a proof. A checker can know the type an argument **ought** to have and still have to compare the types inferred for the two proofs it was actually given. Both inferred types might agree with a third without the algorithm finding agreement between the two.

Turning off a shortcut for the older format fixed the examples. The eventual code puts off comparing those proof types until the other arguments have been checked. Often those arguments decide the question already. The [repair](https://github.com/querygraph/blean/commit/8e1c80461dc1974fe9bfae130385555524da2e6f) records a cost of 1.4 percent more instructions on Mathlib and 1.1 percent on Init.

The suite grew to 424 exports. It can run without an installed Lean by using two small saved exports and expected results. With both toolchains installed it can ask the official checkers afresh.

```sh
BLEAN=./blean python3 tests/test_sets.py
```

The failure in the three-theorem story was a disagreement about how to check a true statement. The failure in Chapter 9 had put a type in the wrong universe. The distinction matters. I want both bugs caught, and I want different accounts of what went wrong.

## The checker we actually shipped

I would like to be able to tell you that we caught this before anybody used it. The version of BLean at [8f64aa0](https://github.com/querygraph/blean/commit/8f64aa0) had already entered the Arena.

Opus went back and tried that version. Astra built it again from the commit and put exactly the same files to three BLean builds. We ran each with one worker and again with eight. For each file we also ran the official checker for its version.

| BLean revision | Files | Disagreements, one worker | Eight workers |
|:--|--:|--:|--:|
| Public on December 26, `8f64aa0` | 424 | 107 | 107 |
| Source edition, `beabaa8` | 424 | 0 | 0 |
| New submission, `dc7cb61` | 424 | 0 | 0 |

The same 107 files got through at both widths. The very first was the direct chain from this chapter. All 107 use the older format. Every time, BLean accepted a proof Lean 4.37 rejected. These were true statements. None of our deliberately wrong controls passed. That distinction matters to a mathematician. To the author of a checker promising the same answer as Lean, all 107 are mistakes.

The official score for that public build was a perfect 502. Our 107 examples were outside the examination. If you keep records of which version vouched for each proof, there is something useful you can do on the morning you learn this. You can find the people who relied on those answers and check their proofs again.

## Whose memory is it?

At this point one might have a certain sympathy for a program that started every proof with a clean slate. We measured what it would cost us. A worker was making some of the most useful things in its possession over and over again.
