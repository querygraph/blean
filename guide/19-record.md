# 19. How to remember a failure

Here is the shortest possible history of an interesting package.

```text
Monday       yes
Tuesday      yes
Wednesday    no
Thursday     yes
```

On Thursday afternoon I have a green light. I also have a customer whose program stopped building on Wednesday. If the light is all we have kept, the customer and I have very little to say to each other.

## Two kinds of repetition

I can go back to the versions in a project's lock file. If a theorem that checked before has stopped checking on those versions, I want to know whether the prover, its environment or the way I ran it has changed.

There is a second question. Somebody is going to put the same package in a new project today. Its dependencies may be specified by ranges. The new project can get newer releases than the ones I locked. Will the proof still go through?

The keeper of a Den can use `rat den reprove` for the latter question. Rat resolves the dependencies afresh within the allowed versions and asks the Rattle prover to do the work again. Releases that a keeper checks again acquire a history. For a local project `rat prove --locked` answers the first kind of question.

There is a rather nice interval in which to do the second experiment. By default [rat gives an update 72 hours](https://github.com/querygraph/rat/blob/348167cdf7302783169dddb4696ce5cccf2baab7/guide/2-using-packages.md) before selecting it. Ask for an exact version, exempt a name with `no-cooldown` or start with a package for which no older release exists, and the wait need not apply. You can also set the interval yourself.

The Den's [reproof code](https://github.com/querygraph/rat/blob/348167cdf7302783169dddb4696ce5cccf2baab7/src/proofs.rs#L345) sets that interval to zero. Suppose a dependency ships on Monday morning. The keeper can try it with the ferry on Monday afternoon. A project taking ordinary updates may still have until Thursday morning to find out about the result. Somebody has to run the experiment during those three days. A waiting period by itself tells us nothing about the proof.

The two exercises can both be useful even when they give opposite answers. Saving a result under just the text `brattle_ferry 0.1.0` would be especially unsatisfactory on a site where the text can refer to two different languages.

## The rule we gave the recorder

Our example uses a real mechanism in rat for accepting the result of another program. The [implementation in Rust](https://github.com/querygraph/rat/blob/348167cdf7302783169dddb4696ce5cccf2baab7/src/proofs.rs) is small enough to read with the experiment.

We are going to put a scute in a temporary directory with its index. Rat will check the local Den. Then we will record a question **about one operation** in a way that lets us observe the history. Nothing in this experiment needs a signing key. No public records are written. The lab directory is discarded at the end. A separate file called `board-record.json` saves the evidence for inspection.

First check what came back from the three clients. A second specification in Python lets us reject a table with the wrong number of lines, a misplaced line or a wrong return value even if the three programs happen to agree.

@@excerpt lab/continuous.py python 52-61

Keep a record of the byte identities of the files and the programs. When the clients run, `capture.py` records their inputs at the beginning and checks them at the end. A failed rerun removes its previous success record. Before accepting any table we compare the current inputs and outputs with the saved ones. This is inexpensive protection against my most frequent laboratory error, leaving yesterday's successful output where I meant to write today's.

We check the package identities against the captured Den information. We also check the scute archive, the client's lock, the Blood client's manifest and the exact export of `Ferry.receipt`. We make a manifest with the scope of the claim, the package identities, the results, the tools and the lab files. We give its digest to rat as the version of our experimental checker.

That last choice is a convention of this demonstration. If you change the binary, the table or the test procedure, you have asked a new question. Rat's records can distinguish the versions. A digest gives you a name for the inputs. It cannot tell you that an untrusted person actually ran the programs. An accountable publisher would need to keep and vouch for the underlying evidence.

## The four turns

Run this after the commands in Chapter 18.

```sh
python3 guide/lab/continuous.py --blean ./blean
```

The script replays the Lean export with official Lean and both BLean paths on every turn. It reuses the captured client tables. On the third turn it damages a **copy of an observation**. The public package and the original output are untouched.

@@excerpt lab/continuous.py python 146-160

The change replaces the first `false 0` with `true 0`. No other row moves. It is exactly the sort of change that a count of seats alone would miss.

| Turn | Evidence presented | Lab result |
|--:|:--|:--|
| 1 | Captured observations | proved |
| 2 | Same observations | proved |
| 3 | First answer changed deliberately | failed |
| 4 | Original observations again | proved |

The words in the last column are the vocabulary of rat's external result format. The name we supply is `BLean lab / Ferry.receipt + board table only`. On the third turn the theorem **still checks**. We have broken agreement with an observation. If the page simply said that the proof of the package had failed, we would have manufactured a rather nasty rumour about the ferry.

The exact failing row and the digest of the deliberately changed bytes are saved with the third event. We have kept the same baseline manifest throughout this experiment in order to exercise a change of result for one question.

## Four runs, three entries

![The second success extends the first entry. Recovery starts a new one.](figures/turns.png){width=100%}

The reader of rat's `assets/proofs.json` sees a count of two for the first success, a count of one for the failure and a count of one for the recovery. Look for the last record for this release and prover. If the version of the prover, the dependency versions, their revisions and the outcome agree, rat can advance the last date and the count. We tried two consecutive failures with different reasons. One entry remained, with a count of two and the **first** reason. Keep the individual diagnostics as well if the distinction matters.

The failure interrupts the run of successes. The final success cannot reach back past it and turn that first two into a three.

An external program is allowed to say `unfinished`. A limit on the checking of a declaration, a timeout or the lack of a compatible dependency resolution can leave us without an answer. A failed attempt to find a proof is itself a different statement from finding an error in the program. In this lab we stop on any unexpected problem with the tools. Only a deliberately failing control gets the scripted failure entry.

## Who remembers Wednesday?

On Thursday, put the record in an envelope and give it to a friend. Come back with a new copy. Can they tell that the Wednesday failure used to be there?

Here is a fifth experiment. It uses an **unsigned, temporary** Den. The program rebuilds the four observations from the book and puts the original aside. It makes three separate copies. We remove the middle result from the first, change it to a success in the second and rewrite just the explanation in the third. We try two checks on each copy.

```sh
rat den check current
rat den check current --base saved
```

| What happened to Wednesday | Current files alone | With the saved base |
|:--|:--|:--|
| Left alone | Accepted | Accepted |
| Missing | Accepted | Refused |
| Labelled proved | Accepted | Refused |
| Reason changed | Accepted | Refused |

In each changed case the first command reported a sound Den with one release. The second told us that a check of `brattle_ferry 0.1.0` had changed. Here is the actual comparison in `guide/lab/history.py`. The call with `--base` supplies the old copy.

@@excerpt lab/history.py python 25-31

Run `python3 guide/lab/history.py` with the version of rat in Chapter 22. The program supplies both directories. It never edits a public release. It also verifies that an unchanged history passes, and that two successive failures have the behaviour we just described.

A snapshot can be perfectly well formed and say nothing about what it used to contain. Somebody has to keep that earlier copy. The [signed Den design](https://github.com/querygraph/rat/blob/348167cdf7302783169dddb4696ce5cccf2baab7/DESIGN.md) includes the hash of the record in the signed list. Successive lists are logged. `rat den history` walks them again. Our small experiment tests the comparison with a saved base. It makes no claim about an operator's signing service.

## Ask Rattle as well

Try the longer form when you have the Rattle worker available.

```sh
python3 guide/lab/continuous.py --blean ./blean --reprove
```

With this option rat checks the scute afresh in the temporary Den. A reserved name prevents another program from submitting a record as if it were Rattle. The command for the actual prover is `rat den reprove`. We check that the earlier three entries for our lab remain intact.

This is the small piece of running software at the centre of the book. BLean can bring an independently replayed Lean theorem to a history beside the result from the language's own tool. The arrangement makes use of rat as it stands. The extra manifest is ours. There is no built-in BLean package class here. There is no assertion on the live ferry page about Wednesday's imaginary passenger.

Our customer from Wednesday can run `rat audit` on a locked project. The [audit in the version we used](https://github.com/querygraph/rat/blob/348167cdf7302783169dddb4696ce5cccf2baab7/src/main.rs#L1457) looks for the last **Rattle** check on a Den release. A failed check can tell the customer which versions the Den tried. The ordinary text report is silent on an unfinished check. External results such as our BLean lab record can appear in `rat info`. They do not trigger that Rattle warning.

What would it take to make such a history useful enough for the person about to ship a program?
