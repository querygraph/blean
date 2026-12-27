# 18. Sixty-five thousand five hundred and thirty-six crossings

A passenger arrives with three friends. There are four seats left. Do they get on?

I like this question because the entire function can be ruined by changing a strict inequality to a weak one. A booking for exactly the remaining number of places should succeed. It is also possible to get the answer right and the account wrong. Say yes, let them on, and forget to subtract the four seats. The next party will notice.

Let us give three programmers the same job. For the first two we will use the code we actually published. For the third we will write a mathematical model in Lean. Then we will have BLean check a proof about the model and put all three answers next to one another.

## Blood

Here is `board` from the published drop.

@@excerpt data/ferry.blood.txt blood 19-26

A mutable parameter is part of the return story even though the declared result is a Boolean. If the party is empty or too large, we return before the assignment. Otherwise the guard gives us the condition we needed to call `reserve`.

Look how easy it would be for a client to test only the returned Boolean. We are going to print two columns.

@@source lab/ferry-client.blood.txt blood

The loop counters have room to reach the stopping point. We convert to a byte only when we know we are below 256. On every iteration we start with a fresh copy of the number of seats. Accidentally carrying the previous passenger's booking into the next experiment is a surprisingly convincing way to create a failure.

## Rattle

Here is the function from the scute. Its contracts have names.

@@excerpt data/ferry.rt rattle 20-32

Read `free.old` and `free.new` as two observations of the same place. The three clauses give us an exact condition for saying yes, conservation of seats in the event of a sale, and preservation of the old value on refusal. The annotation `total` is another part of what we ask of the function.

We fetched the published archive, checked its identity and ran `rat prove --json` on its contents in a local container. The little report is worth seeing in full.

@@source data/rat-prove.json json

All five tests in the scute also passed under `rat test --prove`. Here is the client. The printing loop is outside the proved library. It uses an unconfined entry point. Keep the boundary of the report in mind.

@@source lab/ferry-client.rt rattle

The previous book exercised two Rattle toolchains. This experiment asks a narrower question about the revision in this lock file. If we repeat it with a community compiler, I want another record with that compiler's identity, even if all the rows come out the same.

## Lean

A functional interface makes the state change explicit. Give me two natural numbers. I will return the answer and the number of places left. There is no upper bound on a natural number in the statement.

@@excerpt lab/Ferry.lean lean 1-23

The three conjuncts correspond to `yes`, `paid` and `kept`. There are no test values in this theorem. In the branch where the guard succeeds, either the party is empty or it is too large. In the other branch the party is positive and subtraction will not take us through zero into the part where natural subtraction saturates. The arithmetic tactic `omega` can settle the remaining integer constraints after simplification.

The tactic is a convenient way of obtaining a proof. Somebody still has to check the term it produced. We used Lean 4.37.0 to export `Ferry.receipt` and what it needed. The result was 4,463,482 bytes and BLean counted 1,559 declarations. The official checker and both BLean paths accepted it.

This is a good example of the second door from Chapter 3. The source contains imports supplied by the ordinary Lean environment, a namespace and a tactic. The little source language in BLean has no obligation to understand `omega`. Its kernel can check the result of the tactic along with the rest of the export.

For the comparison we add a separate entry point to the Lean file.

@@excerpt lab/Ferry.lean lean 25-29

We export the theorem by name. We run the entry point to produce a table. It is perfectly possible to prove a correct theorem and put a mistake in the printing loop.

## Run the crossing

Start at the root of the checkout. Use the compiler versions in the lab notes. The Rattle command needs Docker and the first two package installations need access to the Den. The shell scripts use separate disposable client directories.

```sh
sh guide/lab/ferry-lean.sh
sh guide/lab/ferry-packages.sh blood
sh guide/lab/ferry-packages.sh rattle
cmp build/ferry/lean.rows build/ferry/blood.rows
cmp build/ferry/lean.rows build/ferry/rattle.rows
```

`cmp` is quiet on agreement. Here are four places you might like to inspect. The first line is numbered one.

| Free | Party | Line | Answer | Seats left |
|--:|--:|--:|:--|--:|
| 0 | 0 | 1 | false | 0 |
| 5 | 3 | 1,284 | true | 2 |
| 5 | 6 | 1,287 | false | 5 |
| 255 | 255 | 65,536 | true | 0 |

There are 256 rows for every initial number of seats. The one-based line number is `256 × free + party + 1`. Try `sed -n '1284p' build/ferry/blood.rows`.

We obtained three byte-for-byte identical files. Their SHA-256 begins `be3304485f0c7285`. The count of yes answers was 32,640. As a useful second check, with `f` free places we accept exactly `f` positive party sizes. The sum from 0 through 255 is `255 × 256 / 2`. The remaining 32,896 experiments were refusals.

![Green includes the diagonal of exact fits except at zero. The thin left edge refuses every empty party.](figures/grid.png){width=100%}

## All the cases of what?

We have proved a theorem about the Lean function on natural numbers. We have a Rattle proof report for the library containing the specification in this chapter. We have a Blood safety report. And we have run every ordered pair of byte inputs through these three clients, checking both the Boolean and the remaining seats.

That last claim is exhaustive in a useful sense. There are no untested pairs of bytes for these two inputs. If a single comparison in one implementation treats an exact fit incorrectly, our run should show a different row.

Here are things we have *not* exhausted. The possible machine states of code compiled with every version of a compiler. Every execution of a concurrent client. The behaviour of a different target architecture. Every queue of parties. Every way a programmer could call a mutable operation from a larger program.

Nor have we proved that a mathematical function and a compiled binary are related by a semantics-preserving translation. In fact we have done something that leaves a rather ordinary risk. All three authors knew the same English rule. They could all have misunderstood it in the same way. For that we need the person running the ferry.

## A passenger with no ticket

One of the questions I would ask that person is why an empty party must be refused. We could accept it, subtract nothing, leave every safety check intact and still be wrong by the rule in this chapter. A queueing system might count an accepted group as a departure. A charter system might record a sale.

A test of that decision is as small as the first line of the table.

```text
false 0
```

I would like the next chapter to fail on just that line. Then I would like to fix it and see whether anybody remembers.
