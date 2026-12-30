# BLean

BLean is an experimental implementation of Lean 4 in [Blood](https://blood-lang.org/).
It has a native parser, dependent type checker and exporter for a fragment of
Lean 4.37, and a [kernel](docs/kernel-design.md) that checks full Lean and
Mathlib exports. It can also run [Gruszka](https://github.com/jasisz/gruszka)
on them for a second opinion.

[Design and references](docs/design.md) · [Measurements](BENCHMARKS.md)

## Try it

### Homebrew on Apple Silicon

On macOS 15 or later with the Xcode Command Line Tools, you can install the
[29 December 2026 Arena snapshot](https://github.com/querygraph/blean/tree/e9a2bf880465e8afc15d3af4238d7e4870863145)
from the [Homebrew formula](Formula/blean.rb). It builds with Blood 0.0.28
without changing your installed compiler.

```sh
brew tap querygraph/blean https://github.com/querygraph/blean.git
brew trust --formula querygraph/blean/blean
brew install querygraph/blean/blean
brew test querygraph/blean/blean
```

Use `blean native` and `blean export` directly. For `blean check`, install
Gruszka separately and put it on `PATH` or set `BLEAN_GRUSZKA` to its path.
When the formula changes, run `brew update` and `brew upgrade querygraph/blean/blean`.

### Build from source

On Apple Silicon macOS 15+, Linux x86-64 or Linux arm64, install Clang 16+
(or the Xcode Command Line Tools on macOS), current Rust, Python 3 and curl.
From the repository root run

```sh
make bootstrap
export PATH="$PWD/.tools:$PWD/.tools/bin:$PATH"
make test
./blean native examples/Core.lean
./blean check -j 8 examples/Core.lean
./blean export examples/Core.lean > build-core.ndjson
./blean check build-core.ndjson
```

The bootstrap installs [Blood 0.0.23](https://github.com/anomalyco/blood/releases/tag/v0.0.23),
Gruszka 0.4.2 and Susz 0.8.1 under `.tools`. With Blood already installed,
`make` alone builds the binary. After building, `native` and `export` need
no external tools. The `check` command looks up `gruszka` on PATH or uses
`BLEAN_GRUSZKA`.

| Command | What happens |
| --- | --- |
| `blean native [-j N] FILE.lean` | Blood resolves names, elaborates binders and checks every declaration in parallel. |
| `blean native [-j N] FILE.ndjson` | BLean's own kernel checks an export of format 3.1 or 3.2. No other checker runs. |
| `blean export FILE.lean` | Blood checks the source and writes a Lean 4.37 NDJSON export to stdout. |
| `blean check [-j N] FILE.lean` | The native checker runs first. Gruszka then rechecks the generated export. |
| `blean check [-j N] FILE.ndjson` | Gruszka packs the export in memory and checks it. |
| `blean check [-j N] FILE.susz` | Gruszka checks an existing binary export. |

`-j` takes 1 through 256. For source, the Blood runtime caps concurrency at
its pool width. For an export it is the number of checking threads, each with
2 GiB of reserved address space, and reading uses a few more. An exit code of 0 means the requested operation succeeded.
Code 1 indicates a source error or kernel rejection. Code 2 indicates
usage, an operational failure, a resource limit or a declined check.

## What the native path understands

```lean
theorem swapArgs (P Q R : Prop) (f : P → Q → R) : Q → P → R := by
  intro q p
  exact f p q
```

See [Core.lean](examples/Core.lean) for checked examples. The current
grammar covers explicitly typed definitions, axioms, theorems and opaques,
numeric universes, dependent functions, typed lambdas, applications, typed
local lets with a semicolon, and simple proofs using `intro` and `exact`.
The environment starts empty. BLean does not automatically import Init.
It cannot yet compile general Lean programs. Imports, inductives,
polymorphic universes, implicit argument inference, general tactics,
compiled modules, Lake and code generation are open work.

**Trust boundary.** Axioms are assumptions, as illustrated by
[Assumptions.lean](examples/Assumptions.lean). A successful replay includes
them. The native checker is experimental. Use trusted files and continue
to verify with standard Lean. Replaying an export validates its declarations,
not the translation from the original source.

## Verification

* `make test` runs Blood and command-line tests, including a corrupted proof.
* `make test` also runs the native export checker on small right and wrong
  files, with both of its kernels, at one and eight workers.
* `make fuzz` changes valid exports and compares verdicts. `make corpus`
  prepares its inputs from the Arena's published cases.
* `make oracle` needs elan with the Lean version in `lean-toolchain`. It
  compiles the examples with stock Lean, compares kernel digests including
  proof bodies, replays BLean's output with `leanchecker`, and rechecks the
  [scheduler proofs](proofs/Schedule.lean) via Gruszka. Set `BLEAN_LEANOX`
  and `BLEAN_SLEAN` to the paths of LeanOx and slean-kcheck for extra replays.
* `make arena` runs 401 checksum-pinned small exports from
  [LeanOx](https://github.com/querygraph/leanox) at one and eight workers.
  It downloads a verified LeanOx 0.3.3 release under `.tools` if
  `BLEAN_LEANOX` is unset. The macOS build needs Homebrew GMP.
  When Gruszka declines an NDJSON check, the runner gives LeanOx the
  original file. It reports the number of retries. A rejection is final.
* `make arena-gruszka` disables retries. It currently exits nonzero
  because Susz declines four exports that declare the anonymous name.
  Outside the compatibility test, the driver only retries when you set
  `BLEAN_LEANOX` explicitly.

BLean has been in the [Lean Kernel Arena](https://arena.lean-lang.org/) since
[#601](https://github.com/leanprover/lean-kernel-arena/pull/601). No speed
record is claimed. The long-term goal
is fast, independently checked Lean from source through execution.

## License

[Apache License 2.0](LICENSE). See [NOTICE](NOTICE) for what comes from Lean.
