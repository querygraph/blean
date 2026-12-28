# Local measurements

## Stack use and discarded arguments on Apple M1 Max

On December 28, 2026, I compared the local kernel at `ddb928e` with the
changes to worker startup, type inference and conversion. Both included
the format 3.1 proof fixes on top of Arena revision `0f3064e`. Both used
Blood 0.0.25, Clang 21.1.8, thin LTO, frame pointer omission and separate
profiles of the same first 1,738 Init declarations. The host ran macOS 26.2.

Each pair ran both binaries in fresh processes, reversing the order on
alternate pairs. Tables give medians for `blean native -j N`, with elapsed
time including startup, reading, checking and teardown. Instructions
retired and maximum resident size come from `/usr/bin/time -lp`. MB and
GB use powers of ten. The Mac was shared during the tests.

| Short export | Workers | Pairs | Elapsed ms, before → after | Million instructions | Peak MB |
| --- | ---: | ---: | ---: | ---: | ---: |
| `tests/data/init38.ndjson` | 8 | 16 | 8.10 → 7.16 | 55.10 → 37.55 | 44.36 → 31.23 |
| Same, reference only | 8 | 16 | 6.86 → 5.20 | 39.26 → 22.55 | 28.30 → 5.41 |
| `perf/discarded-argument-chain` | 1 | 4 | 1,053 → 7.99 | 4,754 → 24.19 | 1,002 → 9.81 |
| `perf/app-lam` | 1 | 4 | 4,865 → 200 | 15,452 → 2,034 | 3,178 → 228.67 |

For the first three rows I timed direct subprocesses with a monotonic
clock and collected counters in separate runs. On the 39-declaration
file, reference workers no longer build an unused evaluator. With
`BLEAN_REFERENCE=1` the discarded chain previously hit the recursion
limit. The revised reference kernel accepts it. The fast kernel still
has to check the arguments' types even when conversion can skip comparing
their values.

In `app-lam`, 4,000 nested functions used to exhaust the fast worker's
262,144 value slots. Each baseline run retried one declaration in the
reference kernel. Pushing arguments after checking them let all 22 tasks
finish in the fast pass with the same stack limit.

| Full export | Workers | Pairs | Elapsed s, before → after | Billion instructions | Peak GB |
| --- | ---: | ---: | ---: | ---: | ---: |
| Init 4.38-rc1 | 8 | 4 | 0.385 → 0.370 | 11.941 → 11.906 | 0.549 → 0.547 |
| Std 4.38-rc1 | 1 | 4 | 3.230 → 3.295 | 20.068 → 19.973 | 0.495 → 0.494 |
| Mathlib 4.38-rc1 | 8 | 4 | 7.560 → 6.565 | 202.929 → 202.083 | 4.134 → 4.135 |
| Lean 4.37 | 8 | 2 | 2.865 → 2.755 | 57.621 → 57.204 | 1.019 → 1.023 |
| Mathlib 4.37 | 8 | 1 | 252.310 → 165.730 | 3719.899 → 3698.919 | 14.477 → 13.814 |

All eight runs of the 4.38 Mathlib export checked all 838,926
declarations in 820,355 tasks with no work left for the reference
pass. The new checker retired 0.42% fewer instructions and used 0.68%
less total CPU time. Wall times ranged from 6.53 to 11.24 seconds
before and 6.24 to 6.65 seconds after. The large spread in baseline
times makes the difference in elapsed medians a poor estimate of the
kernel speedup. On Std, instructions fell 0.47% while elapsed time
rose 2.0%.

The 4.37 Mathlib pair is a single correctness and resource check.
Both builds accepted 759,038 declarations. For this export format,
the reference checker immediately decides some tasks during the fast
pass. It handled 154,966 of 741,199 tasks before the changes and 154,968
after. Neither build needed another pass. This older proof path remains
expensive. I sampled the baseline for one second during this run.

The test suite passed 124 Blood tests and 57 Python tests, including
comparisons with Lean 4.37 and 4.38.0-rc1. Both versions passed the
example and schedule oracles. Against Arena snapshot `dd49b66`, the
tuned native checker matched all 492 small verdicts at one and eight
workers and all nine available large verdicts at eight workers. The
local link for `navier-stokes-euler` had no target. All 3,000 fuzz
trials (seed 2812) finished with no disagreements. The two kernels
also matched the recorded Lean verdicts on 40 argument-chain variants
at one, two and eight workers, including ten rejections.

## Mathlib on Blood 0.0.25

On December 27, 2026, I measured all 838,926 declarations of the Lean
4.38.0-rc1 Mathlib export (6,744,548,877 bytes). Each process read the
file and checked it from scratch. BLean reported 820,355 tasks and zero
retries on all the verbose warmups. The export's SHA-256 is
`69b9d2463f562f5aef126a74b64629fe55922370edccbbf00540c9c25a46c290`.

The test used an Ubuntu 24.04 x86-64 container with 24 GiB of memory on
a 16-vCPU Linux VM on a Xeon W-2191B. Each checker ran with eight workers.
I ran each of 12 configurations once to warm the file cache, then ran
four shuffled rounds. All 48 timed processes finished. No timed run
read blocks from disk or incurred a major page fault. Durations cover
process startup, reading, checking and teardown. Times and peak
resident sizes are medians. Here are the controls, the two fastest
BLean configurations and both peers.

| Program | Wall s | Range s | Peak GB | System CPU s |
| --- | ---: | ---: | ---: | ---: |
| BLean, previous checkpoint, glibc defaults | 16.9005 | 16.359–19.147 | 3.50 | 15.58 |
| Same binary, glibc settings below | 12.3731 | 12.098–12.486 | 3.70 | 3.48 |
| Eight-slot comparison, same settings | 12.0831 | 11.873–12.353 | 3.73 | 3.48 |
| Also simplify bounded arithmetic, same settings | 12.0492 | 11.850–13.276 | 3.67 | 3.49 |
| [PluPlu](https://github.com/firstpair/pluplu/commit/79758f94e65c5fb9f34d06fe1a802c07ffd9bb43) 79758f9 | 8.4402 | 8.331–8.763 | 4.74 | 4.07 |
| [Orleans](https://github.com/querygraph/orleans/commit/6957560aa5e6b66da2a521fc944f6dd0d5f791cb) 6957560 | 8.7859 | 8.351–10.623 | 5.00 | 5.34 |

All BLean builds used Blood 0.0.25, Clang 18, thin LTO and a profile of
the first 1,738 declarations of Init. The two previous-checkpoint rows
used trial16. It has 16-byte term rows, local variables reused by type
and grouped argument checks. The next two rows are near18 and closer18.
They also skip empty structural-key resets, walk the closure chain once
and compare nearby stack slots in groups of eight. The last BLean row
is closer18. Its executable SHA-256 was
`398cd4e920c26c6dc3d7c4a0c22f4a57d650ef75580138d66a46745057fe345b`.
The previous checkpoint and these two builds were local experiments.
The 0.034 s difference between the new variants is small compared with
the spread of the observations.

The allocator settings reduced the previous checkpoint's median by
26.8%. The fastest BLean median improved on that tuned control by
another 2.62%. The two peers finished sooner and used more memory.
Both used their published commands, including `--lean=format` for
Orleans. The [Lean Kernel Arena](https://arena.lean-lang.org/) uses its
own host and ranks by virtual time based on retired instructions.

The submitted kernel is newer than closer18. For a separate comparison
we counted x86-64 instructions under QEMU with one worker, Blood 0.0.25,
Clang 21, thin LTO and the same training file. Full Mathlib took 249.8
billion instructions for trial16 and 236.6 billion for closer18. Comparing
common arguments and reusing evaluations brought the count to 228.3 billion.
Keeping more information about constants and hashing environments as we
collected them brought it to 224.6 billion, and opening each constructor
once to 223.1 billion. That is the version the Arena has checked since
December 27. Its own host counted 224.2 billion with eight workers and
took 7.09 s, with all 502 scored cases right.

The version after it takes 203.8 billion, 8.6% less:

- Arguments are built at once unless their own head reduces. Terms that
  read variables from 63 on have a table. The table of evaluated terms
  has four times the room, and two applications compare their variables
  first (together 5.6%).
- The build leaves out frame pointers, function types and lists of levels
  are found with less work (1.7%).
- The reader works out both operands of an application together and notes
  the index of a variable beside its id (1.6%).

The next version takes 191.8 billion, another 5.9% less:

- The reader fills the table of terms directly, a block for each thread, and
  reads applications, functions and function types in one loop (2.7%).
- The loop over the arguments of an application borrows the terms once, and
  the compiler can prove its bounds (1.2%).
- A new application of a constant is stored together with its arguments, and
  two of them are compared directly (0.7%).
- Lists of levels stand in one vector, a key beside its value, and the reader
  takes the counts of a chunk once (0.5%).
- The value of a closed term takes one word, with room for twice as many
  terms (0.4%).
- Levels have small tables of a fixed size, and a value is stored at once
  where its place is already known (0.5%).

It also takes a quarter less time. In a shared virtual machine with x86-64
processors and eight workers, Mathlib took 11.2 s instead of 14.9 s. These
are the medians of seven runs of each, taken in turn. The best runs took 10.5
and 14.5 s. The time in the system went from 13.5 s to 5.3 s, because new tables
are now written to before they are read. That may matter less on other hosts.
The peak of memory grew by 0.65 GB, to 4.2 GB.

Two builds from the same source can differ by 0.3%. The training run reads
its file with several threads, and the compiler goes by what they counted.

Apart from the Arena's own numbers these are local measurements. The
table above belongs to the earlier builds.

To repeat the two BLean runs, put the export in `build/mathlib.ndjson`.
The launcher sets `GLIBC_TUNABLES` only for the checker and only when
the variable is unset on Linux. The settings request transparent huge
pages, 64 MiB of spare space, a 32 MiB mapping threshold and a 128 MiB
trimming threshold. Results depend on the OS and allocator.

```sh
sh tools/arena-build.sh
env -u GLIBC_TUNABLES ./blean native -j 8 build/mathlib.ndjson
env -u GLIBC_TUNABLES tools/large-export.sh -j 8 build/mathlib.ndjson
```

## Source checked in Blood

December 25 to 27, 2026. Apple M1 Max, 64 GiB RAM, Darwin 25.2.0, arm64.
The measurements below include process startup and file reads. They were
taken on a working machine with a warm filesystem cache. There is no
comparison here to the [Arena](https://arena.lean-lang.org/) host.

The generator makes 25,000 groups of four declarations. Each group defines
a predicate and proves introduction, elimination and a composition of the
two. The file has 5,511,120 bytes and the parser interns 425,009 terms.
One warmup per case preceded nine timed runs in shuffled order. Each
case produced the same counts. No external checker ran in this test.

| Workers | Median | Min | Max |
| ---: | ---: | ---: | ---: |
| 1 | 194.2 ms | 191.9 ms | 197.7 ms |
| 8 | 127.1 ms | 125.1 ms | 130.4 ms |

Eight workers reduced elapsed time by 35%. The parser still runs on one
thread. A separate eight-worker run used 60,948,480 bytes maximum RSS
according to macOS `/usr/bin/time -lp`. The workload repeats small
declarations and exercises the current syntax subset. It is a poor
predictor of a Mathlib source build.

```sh
mkdir -p build
python3 tools/generate.py 25000 > build/Scale.lean
python3 tools/bench_source.py build/Scale.lean
```

In a separate correctness run BLean exported these 100,000 declarations
as 38,804,345 bytes of NDJSON. Stock Lean, Gruszka, LeanOx and slean-kcheck
accepted the entire export. LeanOx counted zero axioms. To repeat the
first two checks with the pinned stock Lean installed, run

```sh
./blean export build/Scale.lean > build/Scale.ndjson
leanchecker --from-export build/Scale.ndjson
./blean check -j 8 build/Scale.ndjson
```

## Exports checked by BLean's own kernel

December 27, 2026, commit `d2d84bb`, built with thin link-time optimization and a
profile of the first 1,738 declarations of Init, as `tools/arena-build.sh` does.
Eight workers, four runs each on Cedar and Mathlib and three on the others, taking
turns with Gruszka's release build. The machine had other work too, so each run began
when at least 70% of it was idle. The table gives the range in seconds, and
instructions in billions as counted by `/usr/bin/time -l`.

| Export | BLean, s | Gruszka, s | BLean, instr. | Gruszka, instr. | BLean, GB | Gruszka, GB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Init 4.38.0-rc1 | 0.34–0.37 | 0.64–0.66 | 15 | 26 | 0.62 | 0.47 |
| con-leche | 0.70–0.73 | 1.15–1.25 | 33 | 48 | 0.95 | 0.84 |
| Cedar | 0.80–0.87 | 1.42–1.68 | 37 | 57 | 1.00 | 0.97 |
| Std | 0.58–0.63 | 1.04–1.12 | 27 | 42 | 0.96 | 0.74 |
| Mathlib 4.38.0-rc1 | 7.39–8.74 | 11.28–14.14 | 282 | 406 | 5.6 | 4.9 |

Memory is the highest peak of these runs. A day earlier, at commit `1155d10`,
BLean took 483 billion instructions and 9.5 to 10.3 s on Mathlib.

## Full export replay

These runs time the Blood driver **with the external Gruszka kernel**.
The direct Gruszka column gives the baseline for the same executable.
All checks used eight workers. Numbers are median seconds from three
interleaved runs, rotating the first checker each time. A nonacceptance
stops the benchmark. No LeanOx fallback, subset checks, carried verdicts
or persistent proof caches were enabled.

| Input | BLean + Gruszka | Gruszka | LeanOx | slean-kcheck |
| --- | ---: | ---: | ---: | ---: |
| Lean 4.37.0 NDJSON | 1.264 | 1.261 | 2.355 | 3.527 |
| Mathlib 4.37.0 NDJSON | 13.112 | 11.766 | 21.542 | 60.656 |
| Mathlib 4.38.0-rc1 NDJSON | 12.227 | 11.614 | — | — |
| Mathlib 4.38.0-rc1 Susz | 11.028 | — | — | — |

Direct Gruszka was faster in all three paired comparisons. The timings
do not isolate driver overhead from run-to-run variance. Other local
development jobs overlapped parts of the 4.37 Mathlib comparison and
the last packed run. The 4.37 Mathlib measurements used the same
driver interface during development. Repeat these tests on an idle
host before drawing conclusions from differences between rows.

The 4.38.0-rc1 export packed into 713,309,830 bytes. A separate invocation
of `susz pack` took 2.10 seconds. The Susz row excludes this cost. The
NDJSON rows include Gruszka's in-memory conversion.

| NDJSON input | Bytes | SHA-256 |
| --- | ---: | --- |
| Lean 4.37.0 | 811,390,549 | `435ca873e496eb612b9881ad9af21e5b39f630086c234af8cd0ffc7bb276cd5d` |
| Mathlib 4.37.0 | 6,507,391,066 | `43d124cd917b3213b0f98181b923497353fc4fa43f4b590291cda4039f1ae265` |
| Mathlib 4.38.0-rc1 | 6,744,548,877 | `69b9d2463f562f5aef126a74b64629fe55922370edccbbf00540c9c25a46c290` |

Toolchains were Blood 0.0.23, Gruszka 0.4.2 and Susz 0.8.1. The comparison
binaries were the local release builds of LeanOx 0.3.3 and slean-kcheck
from the checkouts described in [the design notes](docs/design.md).
The large exports are external datasets. To measure your own files, follow
the setup in the [README](README.md), then run

```sh
mkdir -p build
"$(lean --print-prefix)/bin/leanexport" Lean > build/Lean.ndjson
python3 tools/bench.py build/Lean.ndjson -j 8
# Optional, with both comparison binaries installed
python3 tools/bench.py build/Lean.ndjson --leanox leanox --slean slean-kcheck
susz pack build/Lean.ndjson build/Lean.susz --threads 8
python3 tools/bench.py build/Lean.susz -j 8
```

## Correctness checks

The two example files produced the same kernel digests as Lean 4.37.0.
Lean's checker, Gruszka, LeanOx and slean-kcheck accepted their exports.
One example deliberately includes an axiom. See `make oracle`.

The [pinned LeanOx regression set](https://github.com/querygraph/leanox/blob/8fb200b2362621b0822d07e71c4e8b8c3dc81dac/test/data/arena.tar.gz)
contains 202 expected accepts and 199 expected rejects. Gruszka matched
201 accepts and 196 rejects with four declines. LeanOx matched the
remaining one accept and three rejects on the unchanged inputs. Both
one and eight workers gave the same counts. These are local tests of
external kernels. They do not measure the coverage of the native checker.
