# BLean: a Lean proof checker written in Blood

![From a castle window, a robot, Alexy and a green alien watch a smiling pterodactyl in a Dracula cape fly past a golden full moon over Transylvania.](../cover/blean-headboard-transylvania-castle.png)

*December 26, 2026 · by Alexy Khrabrov*

BLean checks Lean proofs, and it is written in [Blood](https://blood-lang.org/). Yes, that is why there is a pterodactyl in a cape.

Its first commit is from 1:11 pm on Christmas Day. At 2:53 the next morning it was [merged](https://github.com/leanprover/lean-kernel-arena/pull/601) into the [Lean Kernel Arena](https://arena.lean-lang.org/), where programs that check Lean proofs are compared in public. The Arena gives them all the same files. Some hold correct proofs, up to the whole of Mathlib. Others hold something false, dressed up as a proof.

**BLean is the very first Blood submission to the Arena.** Blood was so new there that our pull request also had to add it to the list of languages, next to Rust, Lean, OCaml and the rest, and upload the Blood logo for the board to show.

Of the 502 tests that count, BLean got **502 right**. Eleven of the 35 checkers on the board can say that today.

## How long does it take?

Mathlib is the largest file there, with 838,926 declarations. Thirty checkers get through it. These are the first nine to finish, and then Lean's own kernel.

| Checker | Mathlib | Right verdicts, of 502 |
| --- | ---: | ---: |
| aitp | 8.5 s | 502 |
| slean | 10.8 s | 495 |
| rpylean | 10.9 s | 469 |
| **BLean** | **14.2 s** | **502** |
| diesis | 15.8 s | 502 |
| sieve | 16.6 s | 502 |
| gruszka | 19.1 s | 497 |
| soulgem | 19.5 s | 502 |
| LeanOx | 21.6 s | 502 |
| Lean's own kernel | 649.2 s | 470 |

These are the Arena's own measurements, one run each, as its board showed them on December 26, 2026. A checker with fewer than 502 may have declined a file and not judged it wrongly.

So BLean is fourth to finish, and second among those that got everything right.

The Arena's own ranking is less kind. It counts instructions, which doesn't reward a program for using more cores. BLean needed 780 billion on Mathlib, aitp 238 billion, and the leanest checker, lojok, 54 billion. In that ranking BLean is **15th**. It finishes early because eight threads are busy, not because it does little.

## Two kernels, and only one may say no

A proof checker has one job: never say yes to something false. The tricks that make a checker fast are also the places where that goes wrong.

So BLean has two kernels. One is plain. It follows Lean's C++ kernel rule by rule and forgets everything between declarations. The other is fast. It evaluates terms, keeps what it learns, and recognizes values it has seen before.

The fast one is only trusted to say yes. Whenever it says no, gives up or meets something it doesn't know, the plain one decides. A mistake that makes the fast kernel say no costs a little time. A mistake that makes it say yes would be a real bug, so that is where the testing goes.

New inductive types always go to the plain one. For everything else in Mathlib, the fast kernel never needed its help.

## From 92 seconds to 4

One declaration in Mathlib took 92 seconds. Why?

To look inside a function, a checker makes up a fresh variable for its argument. Do that twice for the same function and you get two different variables. Everything learned about the first is useless for the second, and the work starts again.

BLean now names the variable by its type, and by a rank just above everything the function's body can mention. That still makes it fresh. But opening the same function again gives the *same* variable, and the earlier results are found again. That declaration went from 92 seconds to 4.

## What happened after the merge

The Arena's board shows the version we submitted in the middle of the night. Work went on until morning.

Reading was wasteful with memory. The whole 6.7 GB file was mapped, and its pages counted as ours. Now it is read in pieces and never held whole. Arguments are checked by their values, so the same one isn't checked twice. Values known to be equal are kept together, as Lean's kernel does.

| Mathlib, on our shared Linux machine | Submitted | Now |
| --- | ---: | ---: |
| Time | 29.9 s | 25.3 s |
| Memory | 12.4 GB | 5.6 GB |

That is one run each, on a slower machine than the Arena's. On an M1 Max, Mathlib takes 9.5 to 10.3 seconds.

An [update](https://github.com/leanprover/lean-kernel-arena/pull/605) with the new version is waiting to be merged there.

## What the tests caught

BLean is written by AI agents, with a human deciding where it goes. So who checks the checker?

First, another model. It reviewed the code and found that BLean's fast reader accepted a wrong definition. If a line in the file had its keys in an unusual order, one term could take the number of another. Over 140,000 random corruptions of files had missed it, because they changed the numbers and never the shape of a line. We fixed it before submitting, and the tests now change both.

Then, the Arena. After the merge we "corrected" a rule for files from older versions of Lean. Every local test passed. The full Arena set said 500 of 501: BLean now refused a correct library. The rule we had copied belongs to two versions of Lean, and the next version dropped it. That change never reached the Arena, and the library is now one of our local tests.

We also plant mistakes in BLean on purpose, to see whether the tests notice. At first many went unnoticed, so we wrote 292 small files, most of them wrong in a single place. Eight planted mistakes still get past the tests. We believe they are harmless, because other checks cover them. That is an argument, not a proof.

## What it is not

BLean has no proof of its own correctness, and it is a day old. Its two kernels also share some code, and a fault there could fool both. Use it as a second opinion, and keep Lean's own check.

The cover says "Lean 4 implemented in Blood". That is where we're going, not where we are. BLean can read and check a small part of the Lean language directly, enough for simple definitions and proofs. Its kernel checks complete exports. Imports, most tactics and running programs are still to come.

## Try it

You need Clang, Rust, Python 3 and curl, on Apple Silicon or Linux. The export also needs Lean 4.37, through elan.

```sh
git clone https://github.com/querygraph/blean
cd blean
make bootstrap
export PATH="$PWD/.tools:$PWD/.tools/bin:$PATH"
mkdir -p build
"$(lean --print-prefix)/bin/leanexport" Lean > build/Lean.ndjson
make pgo PGO_TRAIN=build/Lean.ndjson
./blean native -j 8 build/Lean.ndjson
```

That exports Lean's own library, 184,136 declarations, tunes the build on it, and checks it. The check takes about a second on an M1 Max. BLean is open source, under Apache 2.0.

## What we'll work on

Instructions come first. The leanest checkers need a small fraction of ours, so there is a lot to learn. Several ideas in BLean already come from [Gruszka](https://github.com/jasisz/gruszka), and the [design notes](https://github.com/querygraph/blean/blob/main/docs/kernel-design.md) list what we tried, including everything that didn't help.

If you know a file that BLean gets wrong, [we would like to see it](https://github.com/querygraph/blean/issues).

![The BLean cover: a pterodactyl dressed as Dracula flies past the moon over Transylvania, watched by a robot, Alexy and a green alien](../cover/blean-cover-transylvania.png)
