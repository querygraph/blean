# 16. Are we fastest yet?

No. On December 27, 2026, we measured the distance we had left to go in two ways. They gave quite different answers.

I would still take this bet on a new language. In the time it took to get a first public reading for BLean, Blood itself had moved. Some of the most useful measurements we ever made involved finding out that the program on the scoreboard was no longer the program on our desks.

## A morning in the Arena

Here is part of the [Lean Kernel Arena](https://arena.lean-lang.org/) as captured in the [snapshot of December 27 at 18:50 UTC](https://github.com/leanprover/lean-kernel-arena/commit/0f1680bcad10a23170495b412e58374c0470fdc4), 10:50 in California. I have sorted the rows by the wall time of a successful Mathlib check and selected several for comparison. You can sort the longer list in `guide/data/arena.csv` for yourself.

| Checker | Time, seconds | Instructions, billions | Peak GB |
|:--|--:|--:|--:|
| PluPlu | 8.296 | 197.343 | 4.727 |
| Orleans | 8.354 | 165.107 | 4.998 |
| AITP | 8.505 | 237.620 | 0.855 |
| lojok | 10.624 | 98.515 | 10.116 |
| BLean | 11.063 | 467.826 | 5.285 |
| lean-meat | 54.961 | 66.634 | 14.533 |

Among the 32 checkers with a successful Mathlib run in that snapshot, BLean was **seventh by elapsed time and eighteenth by instructions**. For this comparison I included every successful Mathlib row, even if the same checker gave an incorrect answer on another test. The [recorded job](https://github.com/leanprover/lean-kernel-arena/actions/runs/52032793062/job/160883575431) used [revision 8f64aa0](https://github.com/querygraph/blean/commit/8f64aa0). It printed `checked 838926 declarations (Blood)`. Keep that revision beside those numbers. Another BLean was waiting for a place in the next round.

The Arena's clock symbol has a particular meaning. It gives a virtual CPU time at six billion instructions per second. This lets the organisers compare work across machines. It cannot tell you how much of that work the program did in parallel. Divide BLean's 467.826 by six and you get about 78 virtual seconds. The person with a stopwatch waited eleven.

The lean-meat row took 66.6 billion instructions and nearly 55 seconds on the wall. AITP ran in less than a gigabyte. Suppose I want a second checker running on the same small machine as the first. The memory column might now decide the matter. The person waiting to merge a change to a library may simply want to know who finishes first.

## A second race on the same floor

We shared a 16-vCPU Linux virtual machine with several other projects and took turns using it for timings. One reason we have so many little local experiments in this book is that a quiet turn on a machine somebody else needs is precious.

We built [PluPlu at 79758f94](https://github.com/firstpair/pluplu/commit/79758f94) and [Orleans at 6957560a](https://github.com/querygraph/orleans/commit/6957560a). BLean was now on Blood 0.0.25. Our Linux builds used LLVM 18 with thin link-time optimisation and a profile trained on an excerpt of Init containing 1,738 declarations. Orleans used its Lean format selection. We asked each program for eight workers.

One input, 6,744,548,877 bytes. One version of the mathematical library, exported with Lean 4.38.0-rc1. Every checker was timed from just before starting a fresh process to its exit. We recorded its identity and answer. Reading the input and making sense of it counted. Reading yesterday's verdict would have defeated the whole exercise.

The machine ran a separate warmup for each of twelve configurations. Then it ran all twelve in each of four shuffled orders. The seed was 84110. All forty-eight observations counted. No timed process reported a major page fault or input blocks from disk. One slow experimental run lasted over thirty seconds. You'll find it in the data along with the rest.

Here are five of the rows. Time is the median of the four observations. The range shows the shortest and the longest.

| Program and setting | Time, s | Range, s | Peak GB |
|:--|--:|--:|--:|
| PluPlu | 8.440 | 8.331–8.763 | 4.739 |
| Orleans | 8.786 | 8.351–10.623 | 4.995 |
| BLean 16 | 16.901 | 16.359–19.147 | 3.500 |
| BLean 16 with reuse | 12.373 | 12.098–12.486 | 3.701 |
| BLean closer18 with reuse | 12.049 | 11.850–13.276 | 3.672 |

![Each circle is a timed run. Gold marks the median of four. The axis begins at eight seconds.](figures/race.png){width=100%}

The small numbers after BLean are our lab names for development builds. The one called `closer18` has the kernel we used for the book's 0.0.25 checkpoint, with a couple of extra tests in the latter. The checker in the public run is a different revision. The machines are different. Our local twelve seconds and the public eleven seconds cannot tell you whether the later code is faster.

On **this** machine, to match the best median, we needed to take about 30 percent off the elapsed time of our best BLean row. Try the arithmetic. The denominator for the fraction we have to remove is 12.049, the time we have. The fraction by which the best BLean row exceeds PluPlu uses 8.440 as denominator. That number is nearly 43 percent. Both describe the very same gap.

## The same executable twice

My favourite two lines in this table are the ones for BLean 16. The executable is byte for byte identical. The difference is in the way the system allocator handles space we have finished using.

A colleague working on PluPlu suggested looking at page faults. A program can get a large address range quickly and still have quite a lot of work waiting for it the first time it touches the pages. Give up regions of memory aggressively and you can do that work over and over. A minor fault need never involve a disk.

In our two rows the median number of minor faults went from about 942,000 to 49,000. System CPU time went from 15.58 to 3.48 seconds. CPU time is summed across the workers, so please don't subtract twelve seconds from the time on the wall. Peak resident memory rose by about 201 megabytes. That was the bargain we made on this machine.

The optional Linux launcher in the development work sets glibc's advice for huge pages, the extra space retained during growth and the thresholds for large mappings and trimming. We tested the combination. We cannot attribute the full difference to any one of the settings. Our launcher respects an existing `GLIBC_TUNABLES` choice. There is no reason to change a machine's settings for every other program just to run an experiment with ours.

## A different clock on the Mac

When the Linux machine was busy, Opus made it possible to look at another useful number from the Mac. Build for x86-64 using Blood 0.0.25 and Clang 21. Count instructions under QEMU for one worker. Put the counts beside the generated instructions and the source lines. The clock on the wall during emulation is of very little interest.

Here is a series from the same instrumented setup, all the way through Mathlib. The last two readings came in during the review of this book.

| Lab build | Billions of instructions |
|:--|--:|
| `trial16` | 249.782 |
| `fast17` | 244.222 |
| `closer18` | 236.642 |
| `paired21` | 228.251 |
| `envo23` | 224.589 |
| Submitted `dc7cb61` | 223.118 |

In the last row a little over 60 billion instructions went through `eval_spine`, which handles a function and the arguments applied to it. It was called nearly 160 million times. If you could save ten instructions every time you entered that routine, it would be a reduction of about 1.6 billion instructions. The whole job would still have more than 221 billion to do.

From the first row to the last we had cut the work by 10.7 percent. The submitted version shared the environments of closures and opened each constructor once. We counted Linux user instructions with a single worker. The Arena runs eight workers and measures the hardware directly. We could not use the result to fill in a missing line in either of the other tables.

## The decision before the cutoff

We had one more question for the emulator. We had already proposed [`d2d84bb`](https://github.com/querygraph/blean/tree/d2d84bb62dd242d196ef0270f7bc718b9718785a), which used Blood 0.0.23. Would we give our place in the queue to the new program?

That question arrived while Opus was reading the first draft of this book. An Arena run on a pull request leaves out the biggest exports. We had results on the small ones. Opus checked Mathlib on Linux with the Arena build, and Astra checked all 502 scored exports on the Mac. There was enough time to submit the change and clear the initial checks. There was no time for a race on an idle machine.

At 2:36 in the afternoon in California, the new revision went into [the same pull request](https://github.com/leanprover/lean-kernel-arena/pull/625). The earlier one had already repaired the equality mistake. The new one included further changes to the checks for declarations and to how much it cost to make and compare values. We kept both programs and the same training input. With thirteen minutes left before the cutoff the longer comparison came back.

| One worker, whole of Mathlib | Earlier proposal | Replacement |
|:--|--:|--:|
| BLean | `d2d84bb` | `dc7cb61` |
| Blood | 0.0.23 | 0.0.25 |
| Billions of instructions | 296.651 | 223.118 |
| Calls to `eval_spine`, millions | 192.87 | 159.66 |
| Instructions per call | 435.2 | 377.5 |

The reduction was **24.8 percent**. Going through the application routine fewer times saved work. Each trip was also cheaper. Together these two effects accounted for nearly 24 billion of the 73.5 billion instructions we had saved. Both the compiler and the kernel had changed. This comparison could tell us which program we preferred to send. It couldn't tell us how much credit to give the compiler.

## The right to say fast

I would like a proof checker to be so quick that nobody has to ask whether to run it on every change. A finish in eight seconds is quite a different prospect when a thousand packages depend on the answer. Do all thousand need to run? Which answer is safe to use a second time? What changes if the compiler has a new release but the proof source is identical?

Those questions led us out of the kernel and back to two tools called rat and the Den.
