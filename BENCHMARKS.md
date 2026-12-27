# Local measurements

December 25 to 27, 2026. Apple M1 Max, 64 GiB RAM, Darwin 25.2.0, arm64.
The measurements below include process startup and file reads. They were
taken on a working machine with a warm filesystem cache. There is no
comparison here to the [Arena](https://arena.lean-lang.org/) host.

## Source checked in Blood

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

December 27, 2026, commit `f2ae0ff`, built with thin link-time optimization and a
profile of the first 1,738 declarations of Init, as `tools/arena-build.sh` does.
Eight workers, three runs each, taking turns with Gruszka's release build on a
machine that had other work too. The table gives the range in seconds, and
instructions in billions as counted by `/usr/bin/time -l`.

| Export | BLean, s | Gruszka, s | BLean, instr. | Gruszka, instr. | BLean, GB | Gruszka, GB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Init 4.38.0-rc1 | 0.39–0.41 | 0.69–0.78 | 16 | 26 | 0.62 | 0.47 |
| con-leche | 0.74–0.76 | 1.28–1.37 | 33 | 48 | 0.94 | 0.81 |
| Cedar | 0.87–0.90 | 1.57–1.62 | 37 | 57 | 1.00 | 0.95 |
| Std | 0.64–0.70 | 1.13–1.20 | 28 | 42 | 0.93 | 0.74 |
| Mathlib 4.38.0-rc1 | 7.22–7.58 | 11.19–11.74 | 292 | 405 | 5.6 | 4.8 |

Memory is the highest peak of the three runs. A day earlier, at commit `1155d10`,
BLean took 483 billion instructions and 9.5 to 10.3 s on Mathlib. Later on
December 27 commit `618269d` needed 15, 32, 37, 27 and 281 billion instructions for
the five files, in the order of the table, and 5.6 GB for Mathlib. The machine was
too busy then to time it.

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
