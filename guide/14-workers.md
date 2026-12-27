# 14. Who checks what?

Give eight people ninety-six proofs to check. Put the proofs in bundles of 128. You have just put seven people out of work.

The observation was less obvious in the middle of a program that normally has more than eight hundred thousand declarations to distribute. At that scale the contest is between the cost of finding the next job and the cost of giving one person all the hard ones. The arithmetic changes when you try to use the checker hundreds of times on small exports during development.

## A proof about a scheduler

BLean includes a Lean file about scheduling. I was very pleased with this. Then I looked at the number 256 in the first definition.

@@root proofs/Schedule.lean lean 5-14

For the arithmetic of chunks in `check_module`, the file establishes coverage, ownership, disjointness, a bound on the arithmetic and ordering. In the source checker an index `i` belongs to chunk `i / 256`. If your module has 257 entries, the last entry has a chunk practically to itself. Both versions of Lean we used accepted the file.

```sh
lean proofs/Schedule.lean
```

The theorem talks about a mathematical model with a chunk size of 256. The 128 in my opening paragraph is from the work queue for exports. In a few pages we'll be down to four. The two algorithms live in the same repository. It would be a serious mistake to put a check mark beside the second one on the strength of that Lean file.

This is a small preview of a problem we will face in the Den. When we say that we have proved something about a program, just which part of which program did the theorem describe?

## Four trips to the counter

Astra tried to give each worker roughly four chances to take another run of jobs. Compute the size of a run once, when the file arrives. Keep it between one and 128. You still only have to do one atomic addition to claim an entire run.

@@root kernel/check.blood blood 192-198

Suppose we request eight workers. Divide by 32 and round down. For a small positive job count that might give zero, so we take at least one. Ninety-six jobs give runs of three. There are thirty-two runs. For 131 jobs the runs contain four each and the last contains three. At 4,096 we are back to 128.

Now give the checker two errors. Hide one in the last partial run. Will it see it if that's the only one? If there is an earlier error as well, which one gets reported? We kept a test of the tail and the first error in the suite. It is surprisingly easy to time a wonderfully fast incomplete loop.

Here are the medians of twelve pairs of runs on our shared Mac. We gave both programs the same warmup and reversed their order after each pair. We used eight workers and timed whole processes, including startup. Both were built with Blood 0.0.23. The first two files deliberately have expensive, independent tasks.

| Export | Fixed runs, ms | Sized runs, ms |
|:--|--:|--:|
| Deep 96 | 66.63 | 19.32 |
| Deep 256 | 54.37 | 27.27 |
| Init prelude | 12.86 | 12.57 |
| `args-before-unfold-tree` | 28.88 | 28.94 |
| `app-lam` | 643.99 | 643.46 |

The first two improved in all twelve pairs. For the last, the new version won just five. Its slightly better median would be a poor basis for an announcement.

The experiment also gave us the changed message that led to Chapter 10. I would have been rather pleased with that outcome alone.

## The tree in the names

There is a reason a mathematics library has names like `List.map` and `List.map_append`. The authors have done some of the work of telling us which things are related. They tend to need the same definitions, the same functions and the same facts about those functions. We had gone to a great deal of trouble to let a worker remember such things.

Opus tried giving a worker a whole part of the tree of names. This helped. Now we needed a way of doing the division cheaply, without depending on any particular spelling of a name, without upsetting the order in which declarations are visible and without stranding a slow worker at the end.

The export already gives parents numbers before their children. Take a little tree with five tasks. Suppose their **file order** is

```text
1   Lake.arrive
2   Hill.start
3   Lake.boat.leave
4   Hill.finish
5   Lake.boat.board
```

The `Lake` subtree has three jobs. Two lie below `boat`. The `Hill` subtree has two. Count each task at its name. Walk backwards through the names adding each subtotal to its parent. Now walk forwards and use those totals to lay out adjoining intervals for the children. The root gets an interval big enough for everything. A parent's own tasks have room after its children.

Once we cut this space into segments we can put every task into a segment in a single scan of the file, using counts to find the starts. If in this miniature illustration we make one segment for each of Lake and Hill, the two queues contain `1, 3, 5` and `2, 4`. Notice that `arrive` still precedes the two tasks below `boat`. We sorted by segment and preserved file order within each. The numbering inside a subtree was only a device to decide which segment a task belongs to.

![Two queues from five file positions. Within each queue the original order survives.](figures/segments.png){width=100%}

## A worker can go home early

We use the scheme for a parallel fast pass of at least 8,192 tasks. The number of segments is the task count divided by 4,096, rounded down and constrained to eight through sixty-four. We fall back to the simple queue if the task numbers won't fit in 32 bits or the name table has more than sixteen entries per task. A sparse input should never oblige us to do a large serial sort for the sake of a few jobs.

A worker claims a segment. Within it an atomic counter hands out four tasks at a time. A worker finishing its segment tries to get a fresh one. When all have been assigned it goes around the other segments helping with what remains. There is no barrier at which we need the exact number of workers we requested. If a system gives us fewer threads, somebody can still finish.

The most important number on a task is still its original place in the file. When a worker moves backwards to help, facts from further on in the file might concern declarations that this task cannot see. The worker resets its machine. The reference pass takes tasks one at a time. We order the failures by their original positions.

Why put the reset on moving backwards? A local cache entry can save an enormous amount of work precisely because it lets us skip looking up the name and checking the context again. Doing that with knowledge of a future declaration might let a reference to that declaration pass. A cache can change the meaning of time in a checker.

## Measuring the finish

For Mathlib with four workers the plan itself took 30, 33 and 30 milliseconds in three instrumented runs. The difference between the first and last worker finishing was about 1.3 milliseconds each time. One difficult indivisible task could easily cost more than that. The measurement told us that the ordinary last lap was working well.

In a separate set of paired measurements the median checking phase went from 11,314 to 10,906 milliseconds. Instructions went from about 299 to 290 billion. Opus measured the integrated change with eight workers at 302.8 to 293.3 billion. The difference between the two starting numbers is a useful reminder. Every private table on every worker must earn its own hits.

In one evening we had changed the regularity of the work, the amount of work and the order of the work. To continue to believe the results we needed a better way of asking what had been checked.
