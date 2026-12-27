# 22. Bring your own checker

This chapter is a route through the experiments. Start in the root of the BLean source tree that accompanies this edition. The directory `guide/lab` holds the programs. The files under `guide/data` are observations from the writing of the book. New output belongs under `build`. Save that output separately if you want to compare two runs.

The small exercises do not require Mathlib. You can get all the way from the first ticket to the synthetic examples involving equality without downloading a large mathematical library.

## Build the source edition

The [book branch of querygraph/blean](https://github.com/querygraph/blean/tree/book) contains the lab and the checker at [beabaa8](https://github.com/querygraph/blean/tree/beabaa8e0a30fe6e4d785789e16dcd253630f4cd). If you unpacked the complete source edition, start in the directory that contains `guide`, `kernel` and `Makefile`. For a fresh clone, use this command from outside any existing BLean tree.

```sh
git clone --branch book --single-branch \
  https://github.com/querygraph/blean blean-lab
cd blean-lab
```

The information page gives this edition's Git revision. If the book branch has moved, run `git checkout --detach` followed by that revision. The lab pins the source of the listings, including the historical checker. Use this clean tree for the lab. Blood 0.0.23 refuses to load a package that includes a symbolic link such as one left by a publisher. Build the digital editions in a separate copy. For a quick check of the saved results without installing the compilers, run `python3 guide/verify.py`. It checks the source of each listing as well.

On a supported Mac or Linux machine start with Clang 16 or later, Python 3.11 or later for these instructions, curl and a current Rust toolchain. On the Mac install the Xcode command line tools. The repository's bootstrap also prepares the companion programs. Look at `tools/bootstrap.sh` before running it.

```sh
make bootstrap
export PATH="$PWD/.tools:$PWD/.tools/bin:$PATH"
blood --version
BLOOD_NO_VERDICT_CACHE=1 make test
```

The source base selects Blood 0.0.23. For our release build of this base we also ran the following command with that version of Blood in an isolated copy of the source.

```sh
blood build --release --lto=thin -o ./blean
```

For the first comparison, a development tree with the 0.0.25 changes supplied the second checker. We built a third from the code in the December 27 submission. Merely installing a new compiler will not turn the source edition into that later kernel. The saved records identify the actual executables we used. Locally built executables can have different digests even at the same source revision.

The Blood client for the ferry uses **0.0.25**. If you keep 0.0.23 on the path for building the source checker, open a separate shell for the ferry or put the newer toolchain first after the checker has been built. The resulting `blean` executable can read an export by itself.

## Run the short course

```sh
python3 guide/lab/replay.py --blean ./blean
python3 guide/lab/readers.py --blean ./blean
BLEAN=./blean python3 tests/test_nested.py
BLEAN=./blean python3 tests/test_sets.py
```

`replay.py` constructs twenty exports. It asks BLean about each in ordinary and reference modes, with one, two and eight workers. A successful script means the expected failures occurred in the expected declarations as well. Open `build/guide-tests`. It contains both the little files and their diagnostic output. For example, compare `eq-37-chain.ndjson` with `eq-37-bridge.ndjson`.

`readers.py` exercises the difference between a spelling we can accept, a well-formed wrong theorem and a number the writer omitted. The last two tests run the larger sweeps of Chapters 9 and 10. Their fixtures live under `tests/data`.

## Ask official Lean

Install [elan](https://github.com/leanprover/elan) if you use it to manage the Lean releases. The experiments with two checkers require the distributions containing `lean`, `leanexport` and `leanchecker`. Here is the convention used by the scripts on our machine.

```sh
elan toolchain install leanprover/lean4:v4.37.0
elan toolchain install leanprover/lean4:v4.38.0-rc1
base="${ELAN_HOME:-$HOME/.elan}/toolchains"
export LEAN_437="$base/leanprover--lean4---v4.37.0"
export LEAN_438="$base/leanprover--lean4---v4.38.0-rc1"
```

For a different installation set the two variables to the directories **containing** the respective `bin` directories. Check both `lean --version` lines. A stale `LEAN_SYSROOT` or `LEAN_PATH` can make a compiler of one version try to load a library of another. Start with those overrides unset.

```sh
"$LEAN_437/bin/lean" --version
"$LEAN_438/bin/lean" --version
python3 guide/lab/replay.py --official
python3 guide/lab/readers.py --official
python3 guide/lab/addition.py
```

Expect 140 replays from the first script. The arithmetic script is deliberately separate. It runs eight more exports, six ways in BLean and once with the appropriate Lean. The disagreement on the four changed definitions in Chapter 7 is part of the expected result. Look at `build/guide-addition` for the official diagnostics. If a later checker changes its policy on primitives, preserve the discrepancy and read the reason before updating a test.

For the mixed workload and the distant variable, run

```sh
LEAN_BIN="$LEAN_438/bin" sh guide/lab/mixed.sh
mkdir -p build
python3 guide/lab/wide.py > build/wide.ndjson
BLEAN_NOTES=1 ./blean native -j 1 build/wide.ndjson
```

In the next command the new axiom offers a proof of the wrong proposition. You should see an error at `afterReset` and exit status one.

```sh
python3 guide/lab/wide.py 2120 --wrong > build/bad-wide.ndjson
./blean native -j 1 build/bad-wide.ndjson
```

The recursion example in Chapter 13 is a separate Blood test. Make a new directory, copy `guide/lab/height.blood.txt` to `main.blood` there and `guide/lab/height-package.blood.txt` to `package.blood`. With Blood 0.0.25 run `blood test --engine native` in that directory. The supplied form is the one with the direct field reads.

## Try three generations of BLean

The next commands make two separate source directories under `build`. From a source archive without Git history, fetch a mirror first. From a Git checkout you can use the local history if it includes the submission. This example uses the same mirror either way. Both earlier revisions are ancestors of the submission. Finish building the source edition first. If you need to rebuild it later, begin with a clean tree so Blood 0.0.23 sees just one package.

```sh
mkdir -p build/public build/submitted
git clone --bare --branch arena-next \
  https://github.com/querygraph/blean build/history.git
git --git-dir=build/history.git archive \
  8f64aa04949bf2334de73f3cc0be819989272199 |
  tar -xf - -C build/public
git --git-dir=build/history.git archive \
  dc7cb614e4ab6fa9d36339ab6011252782ea0961 |
  tar -xf - -C build/submitted
(cd build/public && sh tools/arena-build.sh)
(cd build/submitted && sh tools/arena-build.sh)
```

The three programs can now take the same examination. The small 424-file run needs the two official Lean distributions.

```sh
python3 guide/lab/versions.py pairs \
  --historical build/public/blean --source ./blean \
  --submitted build/submitted/blean --out build/pairs.json
```

Look for 107 disagreements, then zero and zero. The larger exercise needs the pinned test collection and a third Lean distribution so that we can compare the two official answers on `eta_rec_prop_written`.

```sh
elan toolchain install leanprover/lean4:v4.36.0
export LEAN_436="$base/leanprover--lean4---v4.36.0"
git clone https://github.com/pmatos/lojok build/lojok
git -C build/lojok checkout --detach \
  3c1aca064ce13ec0935c4615496e4c8fbd1eb13e
python3 guide/lab/versions.py labels \
  --source ./blean --submitted build/submitted/blean \
  --lojok build/lojok --out build/labels.json
```

The script calls official Lean for the files labelled for rejection that BLean accepted. In the report, 0 means accepted, 1 rejected and 2 declined or unable to finish. We keep the two BLean answers in order, normal first, then reference.

## Recreate the ferry

Here we need Docker for the Rattle compiler, the Blood 0.0.25 CLI, the 4.37.0 Lean distribution and the version of rat we used. Build the latter from the [pinned source](https://github.com/querygraph/rat/commit/348167cdf7302783169dddb4696ce5cccf2baab7). An isolated Cargo installation leaves any other rat in place.

```sh
cargo install --locked --root "$PWD/build/rat" \
  --git https://github.com/querygraph/rat \
  --rev 348167cdf7302783169dddb4696ce5cccf2baab7 rat
export PATH="$PWD/build/rat/bin:$PATH"
rat --version
blood --version
export LEAN_BIN="$LEAN_437/bin"
```

The first two version checks should give rat 0.3.0 and Blood 0.0.25. The Rattle revision is `3237c1496bb7566637d2bacf51c67d8c984d4e56`. On the Mac we used the local Linux container run by rat with a separate worker called `blean-book`. The first run can involve a substantial download. The clients make real installations in temporary directories. Allow space for the toolchains and the container.

```sh
export RAT_WORKER=blean-book
export BLEAN="$PWD/blean"
sh guide/lab/ferry-lean.sh
sh guide/lab/ferry-packages.sh blood
sh guide/lab/ferry-packages.sh rattle
python3 guide/lab/continuous.py --reprove
```

The final command can use a local copy of the published scute with `--scute PATH`. It checks the archive identity. Without `--reprove` it still replays the model and tests the history, without calling Rattle for an additional proof of the scute. An unexpected compiler or a changed graph should send you back to the inputs.

Look for `build/ferry/board-record.json`. You can compare it with a saved observation even when the identities of your tools differ.

```sh
python3 guide/lab/compare.py \
  guide/data/board-record-25.json build/ferry/board-record.json
```

That exercise prints the names of the changed fields. Use `--checker-only` only when the experiment is meant to isolate the BLean binary. For simultaneous experiments use separate output directories. The ferry shell scripts accept the directory as their final argument. Pass it to `continuous.py` with `--out`.

To try the extra history experiment in Chapter 19, the saved book record and rat suffice. The script fetches the pinned scute unless you provide a copy with `--scute`.

```sh
python3 guide/lab/history.py
```

Compare `build/history.json` with `guide/data/history.json`. Expect the comparison with the old base to catch all three changes, and an unchanged copy to pass.

## A full library

You need the **export** of a library. The directory containing a Lean project is not an export. On a machine with the approved file already available, use the following once you have set `MATHLIB_EXPORT` to its path.

```sh
BLEAN_NOTES=1 ./blean native -j 8 "$MATHLIB_EXPORT"
BLEAN_COMPARE_READERS=1 ./blean native -j 1 "$MATHLIB_EXPORT"
```

These are two different experiments. The first performs the check and records the work. The second compares the graphs made by the two readers. The output `readers: same` does not stand in for a proof verdict. Both commands can need several gigabytes of memory. Do the second on its own.

For a race, keep a copy of the unmodified input, publish its identity, record the build command and profile, and make the job count explicit. Mix the order of the programs before you take the first measurement. Keep warmups separate, count every timed trial and save the raw observations. To measure the effect of file caching, make that a separate comparison. A large library already in the operating system's cache and a fresh file on disk give different questions to the stopwatch.
