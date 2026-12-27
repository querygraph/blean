# 15. A test for the tests

How many mistakes can a proof checker have on the morning it passes Mathlib?

One way to find out is to put some in. Take a table that remembers the answer to a question with two parts. Make it forget to look at the second part. Put a good case next to one that should fail because of that second part. Run all the tests you normally trust. If the program is still green, congratulations. You have learnt something important about your tests.

We owe a particular debt here to the example of [lojok](https://github.com/pmatos/lojok) and its author. When we tried fourteen deliberate mistakes in the fast kernel's tables, our own examples caught three. Even putting two collections of examples together, we missed nine.

## Two places to make a change

We can change the checker, as above. We can also change the mathematics it is asked to check. The two experiments have quite different interpretations.

If we swap two arguments in the checker and every test still passes, we want to know whether there are any cases where that swap matters. If we swap two terms in a proof and the checker still accepts it, we first have to ask whether we have made a different good proof.

Take the ticket from the first chapter. Let `P` and `Q` happen to be the same proposition, or give a theorem two different proofs of `P`. Interchanging proofs can preserve the claim. Change the reference from `p` to the **type** `P`, as we did at byte 591, and now we have a reason to expect a particular error.

We tried changing variables, universe levels, arguments and binders one at a time. The permanent `tools/reuse.py` suite makes 292 small exports. The useful case for a cache is often two examples in one file, with just enough in common to reuse the wrong answer. The order matters. Running either case in a fresh process can leave the mistake completely invisible.

Another thirty changes in conversion, reduction, keys and the checking of inductive types found some striking omissions. A match could take extra arguments in the wrong order. A term under one binder could be given the key for the same written term under two. A family could be applied to parameters other than its own. We added cases for those.

The design notes still list planted changes for which we lack a distinguishing test. Some checks may follow from other invariants of the program. When we believe that, we owe the reader the argument and an account of how it might fail. A dead check, a missing test and a missing example of a real bug all look the same on the first morning.

## The great pile of changed proofs

One exploration covered 20,561 changes and turned up the expensive subtractions in Chapter 8. In those investigations Opus passed 5,570 accepted cases and a sample of 560 rejected ones to official Lean. The reported answers agreed. We also kept a repeatable set of 13,896 changed declarations for comparing development versions. Please don't add those counts together. A single interesting proof may have had a very busy day.

Here is the entire summary of a diagnostic build of the 0.0.25 checkpoint. We made it record the result of the fast path even when an earlier answer might have saved the work.

@@source data/changed.txt text

There are two comparisons to make, one horizontal step at a time. Column one is an earlier recorded fast result. Column two is what the candidate fast kernel did. They agree in every row. Column three is the reference kernel in this experiment.

Of the fifteen cases outside the two large rows, thirteen have a fast negative with a reference decline. One has a fast decline with a reference negative. One gets two declines. There is no row with yes on one side and no on the other. There is also no warrant for announcing 13,896 decisive independent confirmations. We have a particularly good way of finding a *change* in the program.

Try taking the tables down to one entry, starting a fresh session on every declaration or enabling the expensive work from the very first step. Such builds are useless for setting speed records. They change the likelihood that one operation has left something in the way of the next.

## Test a decision that saved work

How do we check that it was safe to skip a calculation? Make a slow version of the program that does the calculation and watches.

We did that for domains that the fast path thought it already knew, for the copies of functions, for the things a worker kept at the end of a session and for the fingerprints we built while packing a row. There is a nice practical advantage here. An error found in a comparison of the two ways to build one row points much closer to its cause than a disagreement on a declaration a million steps later.

Astra also compared 660 small examples about binders and function domains with official Lean. There were 270 acceptances and 390 rejections. The work on memory and on the reader has its own collections of partial chunks, interrupted writes and unusual but legal input.

Another useful test changes the representation while keeping the meaning. Reorder the keys in a JSON object. Put in a space. Remove the newline at the very end. If we know that our format permits the change we can demand the same verdict. Repeat an identifier or leave a number out and we have a different expectation. The checkpoint ran 10,000 random trials on 224 source exports, seed 2517. The counts broken down by kind are in `guide/data/fuzz.txt`. Several changed files were accepted, just as we expected. A run that made every single change fail would be a terrible result for the layout tests.

The hardest test to write when two implementations agree is often a test of the code they share. Remember the twelve inductive examples we added in Chapter 6. Comparing two modes that call the same positivity check could let every one of those errors through.

## Other people's labels

Take the [3,318 small exports in lojok's collection](https://github.com/pmatos/lojok/tree/3c1aca064ce13ec0935c4615496e4c8fbd1eb13e/tests). What I like about this examination is that somebody else thought up the questions. Each file comes with an expected answer. We gave each file separately to the normal BLean command and to the reference checker at one worker. The three columns below are the answers from the normal command.

| Revision | Label | Accepts | Rejects | Declines |
|:--|:--|--:|--:|--:|
| Source, `beabaa8` | Accept | 642 | 80 | 162 |
| Source, `beabaa8` | Reject | 47 | 2,106 | 281 |
| Submitted, `dc7cb61` | Accept | 642 | 80 | 162 |
| Submitted, `dc7cb61` | Reject | 1 | 2,159 | 274 |

Forty-seven files asked for a rejection and got through the source edition. On fourteen of those the reference mode declined to decide. In the submitted build the two modes agreed on the exit code of every file. The 36 examples in the `limits` directory among those 47 give a clue about how much of this is a question of what a kernel is willing to compute. Other cases concern the file format, declarations of quotient operations and the distinction between `have` and `let`.

A label is a request to investigate a discrepancy. So we also asked the official checker that went with the writer of each of the 47 files. Twenty-four came from Lean 4.36.0 and twenty-three from 4.38.0-rc1. Each checker rejected every one of its own group. Change the question slightly. Take the twenty-four older files and ask Lean 4.37.0. One answer changes.

That file is `v436/eta_rec_prop_written.ndjson`, the single acceptance in the last row. The rules about a structure's eta and the treatment of a proof in a recursor changed. BLean uses the 4.37 rules for exports with format 3.1, including files that an older release wrote. You can faithfully read the format while answering the question of a different release. Remember the bottom half of the addition table as well. The version and identity of the prelude matter.

The first and third rows are worth keeping. They are identical, with 80 rejections and 162 declines where an acceptance was wanted. A more generous policy about missing recursors, for instance, would give us a different comparison. We want to know where we stopped. Did the reader object to the format? Was the block complete? Did we reach the theorem the author of the example meant to test?

## The public examination

The Lean Kernel Arena supplies another kind of test. For the local replay we saved one line of evidence per scored file. The candidate gave 268 expected acceptances and 234 expected rejections. No retries by the test driver were needed. Twelve further files permitting either outcome were outside those 502. Those are powerful facts about that particular collection of files.

They leave several questions open. What if the next export uses a new form for a string? What if a single declaration requires more stack? Did we use the same binary the public site did? Who decided which version of Lean the file represents?

We know of a specific thing a perfect score missed. The earlier Arena build accepted the 107 proofs in Chapter 10 that Lean refused. Both that checker and a checker with the repair can get every file on this examination right. Adding a single one of the discriminating files would separate them.

I have put the reduced local record in `guide/data/local.json` and a record of the public snapshot in `guide/data/arena.json`. It is time to see how easy it would be to draw the wrong conclusion by joining those files on the word `blean`.
