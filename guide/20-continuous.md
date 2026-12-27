# 20. Thursday's build

Thursday in our imaginary week came on a Saturday. [Blood 0.0.25](https://github.com/anomalyco/blood/releases/tag/v0.0.25) appeared at 10:47 p.m. California time on December 26. At 4:26 the next morning the Den had a new report for the published ferry. Five safety checks out of five again, less than six hours after the compiler appeared.

We know both times from the records. We should be careful about what happened in between. In [the version of rat we used](https://github.com/querygraph/rat/blob/348167cdf7302783169dddb4696ce5cccf2baab7/DESIGN.md), the nightly job reported the availability of a new Blood. A person still had to fetch the compiler and begin the count. Continuous proving can start with a person who remembers to run the command.

Suppose we build the proof checker with it. Do we have to prove the ferry again?

I would start by asking a more modest question. Can we check the **same** proof with the new checker? There is an inexpensive experiment we can do before asking anybody to change a line of Rattle.

## Change one thing that a reader can name

We took a BLean executable built from the public source revision with Blood 0.0.23. We took the development version built with Blood 0.0.25. Both went through the four turns in Chapter 19 with the very same export and the very same captured rows.

You can make the comparison on the saved records with nothing but Python.

```sh
python3 guide/lab/compare.py --checker-only
```

@@source data/compare.txt text

The two short numbers name manifests. The comparison recalculates their identities, checks the four outcomes against the history, verifies that each of the three clients is accounted for and looks for differences down to individual fields. We asked for one particular result. The only difference *inside the lab manifest* should be the identity of BLean.

The separate reproof by Rattle appears in the second record. It is an additional observation outside the manifest. In fact, the two runs were made in two different temporary registries. We could have omitted that distinction to make a cleaner story about repeating the experiment. It is quite important when we come to use the results.

Even this carefully delimited test does not tell us the effect of changing just the Blood compiler. The source of the checker changed too. Call the new executable a new checker and the claim is precise. To attribute a performance difference to the compiler alone, hold the sources, build settings, profile, host, worker count and workload fixed.

We repeated the four turns with the exact [submission](https://github.com/querygraph/blean/commit/dc7cb61) after the draft was finished. Its record has a third identity. Again only the BLean executable changed inside the manifest. The test is useful even when it tells us the same story three times. A person who asks which version answered on Wednesday can now get an answer.

```sh
python3 guide/lab/compare.py --checker-only \
  guide/data/board-record-25.json \
  guide/data/board-record-dc7cb61.json
```

## What I would put on the release page

The following is a design for a richer entry in the Den. Everything in the right column of the first table was available to us in the experiment. The arrangement of the page is a proposal.

| Question about this ferry | Evidence to show |
|:--|:--|
| Which rule? | `board` on a single party, including zero |
| What was proved in Lean? | `Ferry.receipt` for all natural numbers |
| What replayed the proof? | The export, official Lean and the three BLean builds |
| What did Rattle prove? | The package report, revision and three named clauses |
| What did Blood prove? | Five safety obligations in the package report |
| How did we compare them? | Every byte pair, Boolean and final count |
| What failed? | The deliberate damage to the first observed answer |
| What is still open? | A proof relating the compiled implementations to the model |

I would make the last entry as easy to find as the first. The person selecting a package is often the person who knows exactly why an open question matters.

For this application, the external lab record belongs beside the ordinary Rattle record. The Blood drop has its own report. It is possible to read both through rat today. The relationship between the two releases, the Lean theorem and the table comparison lives in our accompanying manifest. Simply using the bare package name as a key would fail on the first example in this book.

## What has to run again?

Try the following maintenance exercise. For each change, put a pencil mark against the earliest result it can invalidate. Start there. Follow the arrows to the results that depend on it.

| Change | First work to revisit |
|:--|:--|
| Reword the book's cover | The book build |
| Fix the Blood client printer | Rebuild the client and compare its rows |
| Change a contract on `reserve` | Recheck the package and callers that rely on it |
| Move the Rattle compiler | Reprove the resolved scute and rerun its client |
| Move the Lean elaborator | Export afresh, compare statements and assumptions, replay |
| Change the BLean binary | Replay the saved exports and the negative controls |
| Find a fault in a checker | Revisit the answers vouched for only by that version |
| Change what counts as boarding | Revisit the specification before trusting any old result |

The first line is a surprisingly good test of the design. The repository contains the book, its proof examples and a build recipe. Hashing the entire repository into a single question would require rechecking the mathematics to correct the spelling of a passenger's name in the text. Omitting a file used in a code generator would make the opposite mistake.

Our own experiment is conservative. The script that builds the clients participates in the manifest. If we improve the script, we ask for new observations. A production service can get more precise as it learns what is safe to reuse. It can also preserve both the old and new reports and point straight to the difference.

Go back to `8f64aa0`. Imagine the Den had recorded every accepted proof with the identity of that checker. On the morning of December 27 we could have selected the records that relied on it. We could have asked which had an independent Lean replay, which involved the older format and which results had been used by other packages. We would have had a list of people to tell. That is a practical reason for keeping the number of a prover beside its answer even on a day when every answer is green.

## What a continuous prover must never do

Apply the lesson of Chapter 10 at the scale of a registry. We have the following attractive chain.

* A proof about a mathematical model.
* A program with contracts that read like the model.
* A compiled binary of a program bearing the same name.

A reader might find each of the adjacent steps convincing. We cannot get the theorem about the binary by joining the three into an equivalence class. What relates the model to the program? What relates that program to this executable? What assumptions must an actual caller satisfy? The observations from the ferry give us one very good answer within the bounds of the experiment. They give us no more than that.

A continuous prover also needs to remember the unpleasant days. If a dependency no longer resolves, that is a fact about the present build. It need not invalidate the theorem checked last week on a particular export. A report that says the new combination is open, with a link back to the last one that worked, gives a maintainer two things to try. Downgrade the dependency or repair the proof.

## A proof checker as a library customer

Blood is in an unusual position in this example. It implements a package. It also implements a checker for a proof in another language about the same small rule. A failure in one toolchain could affect two of our results. That makes the official Lean replay and the independently built Rattle program particularly welcome. Counting green lights would conceal this relationship.

There is a useful direction for the next step. Give a project a way of declaring a named obligation together with the exact artifacts on which it depends. Let a Lean producer supply an export. Run BLean in a fresh process, keep its exit status and diagnostic and compare with the designated Lean toolchain. Keep a second record for the way the implementation is connected to the theorem. Let the Den tell the next person how long each of those results has been true, on which inputs and under whose care.

There is a place here for an ambitious compiler project. Every advance in the cost of a clean independent check makes it more attractive to run another one. There is a place for a multilingual package manager too. It can tell us which question is worth asking again.
