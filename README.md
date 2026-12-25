# BLean

An experimental implementation of Lean 4 in [Blood](https://blood-lang.org/).
The first executable replays complete Lean exports with
[Gruszka](https://github.com/jasisz/gruszka) 0.4.2. The goal is a fast
independent implementation with reproducible comparisons against
[LeanOx](https://github.com/querygraph/leanox), [slean](https://github.com/vjeux/slean)
and standard Lean.

## Build and replay

With a current Rust toolchain, Python 3 and Clang 16+ on Linux x86-64,
Linux arm64 or Apple Silicon macOS 15+, run

```sh
make bootstrap
export PATH="$PWD/.tools:$PWD/.tools/bin:$PATH"
make test
./blean check -j 8 path/to/export.ndjson
```

The bootstrap installs Blood 0.0.23, Gruszka and Susz under .tools.
Gruszka packs NDJSON in memory. For repeated checks, run
`susz pack input.ndjson input.susz` once and `./blean check input.susz`.
Exit codes are 0 for accepted, 1 for rejected and 2 for no verdict.
Set `BLEAN_GRUSZKA` to select an executable explicitly.

## Regressions

`make arena` downloads a checksum-pinned set of 401 small Lean Kernel Arena
exports from LeanOx and checks them at one and eight workers. This is a
subset, not an official Arena score. Gruszka alone declines four files
that declare the anonymous name, so this strict target exits nonzero.
With LeanOx 0.3.3 installed, run `BLEAN_LEANOX=/path/to/leanox make arena`.
This explicitly enables a second checker for NDJSON conversion declines.
It checks the original export and identifies its verdict separately.
A rejection is final. Use trusted inputs and keep standard Lean in the loop.
