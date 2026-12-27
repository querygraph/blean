# 23. The notebook and the ticket

When somebody quotes a number from this book I hope they will put a date and a noun after it. Seconds for what file? Instructions on what architecture? A proof of which theorem? A yes from which program?

Here are my notes for the next reader who wants to check up on us. This is the December 27, 2026 edition.

## Which BLean?

BLean entered the Arena with [pull request 601](https://github.com/leanprover/lean-kernel-arena/pull/601), at [44c757f](https://github.com/querygraph/blean/commit/44c757f8140ae6e77090cbb5ab65d90e3f980a1a). [Pull request 605](https://github.com/leanprover/lean-kernel-arena/pull/605) brought [8f64aa0](https://github.com/querygraph/blean/commit/8f64aa04949bf2334de73f3cc0be819989272199) later on December 26, California time. The latter is the measured revision in the first table of Chapter 16. It has its own date inside the later snapshot. A scoreboard can contain measurements from many runs.

The source edition of this book reads its kernel listings from [beabaa8](https://github.com/querygraph/blean/tree/beabaa8e0a30fe6e4d785789e16dcd253630f4cd). Start with the [source checker](https://github.com/querygraph/blean/blob/beabaa8/docs/design.md) and the [kernel design](https://github.com/querygraph/blean/blob/beabaa8/docs/kernel-design.md). For a useful argument with both documents, read [Astra's first review](https://github.com/querygraph/blean/blob/beabaa8/ASTRA-REVIEW1.md) and [second review](https://github.com/querygraph/blean/blob/beabaa8/ASTRA-REVIEW2.md). Read the response in the design as well. Some of our first recommendations were wrong.

The later Blood 0.0.25 work is a series of working builds. The one we call checkpoint 17 in the lab is `trial17`. Its additional tests accompany the kernel of `closer18` from the Linux comparison. The name of an experiment need not be in historical order. We used `paired21` for a later one-worker instruction count. The [December 27 submission](https://github.com/leanprover/lean-kernel-arena/pull/625) is [dc7cb61](https://github.com/querygraph/blean/tree/dc7cb614e4ab6fa9d36339ab6011252782ea0961). For a reader who wants the new kernel, Chapter 22 gives the build and the comparison with the earlier two.

The stories of the development work also draw on our joint lab notebook and unpublished reviews by Astra, Opus and Fable. Short labels like `de1ea1a5` identify the contents of development patches. They are not Git revisions to check out. Wherever a historical result is important to a practical lesson we have tried to preserve the corresponding small experiment or the observation itself. A reading taken during development is not a guaranteed result of building the current tree.

## Where to find a question in the code

| If you want to ask about | Start here in the source edition |
|:--|:--|
| Which checker runs | `main.blood` and `kernel/check.blood` |
| The unusual line in an export | `kernel/load.blood` and `kernel/load_fast.blood` |
| Which operations the machine may compute | `kernel/admit.blood` |
| Whether an inductive type is allowed | `kernel/induct.blood` |
| Sorts and their levels | `kernel/level.blood` |
| The ordinary conversion algorithm | `kernel/convert.blood` |
| A worker's memory and its sessions | `kernel/value.blood` |
| The meaning of a copied function | `kernel/copies.blood` |
| A key or a comparison | `kernel/value_key.blood` and `kernel/value_convert.blood` |
| A type inferred on the fast path | `kernel/value_infer.blood` |
| A reduction or a projection | `kernel/value_reduce.blood` |
| What the tests didn't catch | The last sections of `docs/kernel-design.md` |

Our two kernels share the code that checks inductive blocks and admits native operations, as well as a representation of the store and, in some circumstances, a reader. An agreement between them is a useful way to test a change. Official Lean is an essential extra witness. For more on the underlying system see [Theorem Proving in Lean 4](https://lean-lang.org/theorem_proving_in_lean4/) and the [Lean language reference](https://lean-lang.org/doc/reference/latest/). Use the [Lean sources](https://github.com/leanprover/lean4) at the relevant release when you need to settle a question about a particular version.

## The evidence in this edition

The lab ships with the proof of the ticket on paper and in machine-readable form. The following small files stand in for a much larger collection of measurements.

| Under `guide/data` | What to look for |
|:--|:--|
| `ticket.ndjson` | The byte we changed |
| `replay-23.json` and `replay-25.json` | Twenty exports, their identities, expected results and actual runs |
| `addition-23.json` and `addition-25.json` | The four agreements and four disagreements on arithmetic |
| `changed.txt`, `extra.txt` and `fuzz.txt` | The diagnostic comparisons, additional labels and random trials |
| `pairs.json` | 424 exports, three revisions, two worker counts, official answers |
| `labels.json` | 3,318 labelled files and replays of the disputed acceptances |
| `local.json` | All 502 locally scored file names and verdicts |
| `arena.json` and `arena.csv` | A public snapshot and the Mathlib rows used for comparison |
| `linux.json` | Settings, binary digests, twelve warmups, then four rotations |
| `x86.txt` and `submission.json` | One-worker counts, input and executable digests, source files and profile excerpts for the two proposals |
| `rat-scute.json` and `rat-drop.json` | The two releases as seen by rat |
| `rat-prove.json` and `profile25.txt` | Our separate checks of the package contents |
| `ferry-export.json` | The model theorem, version and export identity |
| `board-record-23.json` and `board-record-25.json` | The first two lab manifests, turns and histories |
| Files ending in `-dc7cb61.json` | The replay, arithmetic and ferry experiments on the submitted checker |
| `history.json` | What the unsigned Den could tell us with and without a saved base |

For the full Mathlib comparison the SHA-256 of the input was

```text
69b9d2463f562f5aef126a74b64629fe55922370edccbbf00540c9c25a46c290
```

The prepared records allow a reader to recompute a median without acquiring a file of nearly seven billion bytes. They cannot reproduce the performance of a particular processor on a different one.

For Blood we used the [0.0.25 release](https://github.com/anomalyco/blood/releases/tag/v0.0.25) as well as the compiler pinned by the source edition. The [rat sources](https://github.com/querygraph/rat/tree/348167cdf7302783169dddb4696ce5cccf2baab7) explain the distinction between a recorded proof, a fresh run and a check submitted by another program. The ferry code is from [firstpair/brattle](https://github.com/firstpair/brattle), released under Apache 2.0. The accompanying [Continuous Proving](https://firstpair.org/books/continuous-proving/) takes the larger view of this work.

## Acknowledgements

I built BLean with Claude Opus, Claude Fable and Astra in OpenAI Codex. Fable's [seven commits](https://github.com/querygraph/blean/compare/3eccce8...8f64aa0) on December 26 included thin link-time optimisation, the evaluation of applications, the layout of environments and the reader. Opus and Astra kept questioning one another's results. Opus reviewed the completed first draft of all 23 chapters in the original BLean session. That review sent us back to run the old public checker, to test the meaning of a Den history and to tell both stories here. The credit for a counterexample belongs as much to the person or program that made it small enough to understand as it does to the one that first noticed a different answer.

We owe the authors of Lean and Mathlib a particularly fine examination paper. The other checkers, their authors and the people running the Arena made that examination much harder and much more interesting. The builders of Blood and Rattle gave us the tools with which to try it. The ferry is indebted to everyone whose first question about a proof report was what, exactly, had been proved.

## The return journey

Open the little file we began with. Move to byte 591. We can finish this experiment with a pencil.

At that point we have two propositions and two proofs in scope. We have asked to see a proof of the first proposition. We can put our finger on the particular proof we have been offered. The name of the proposition will not do.

That is what I want to be able to do when a program comes to me with a thousand dependencies, written in six languages, compiled yesterday and proved again this morning.

Put my finger on the proof.
