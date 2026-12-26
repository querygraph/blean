# BLean review 2 — What does a successful check establish?

25 December 2026 · Working tree based on `baf7953` · Blood 0.0.23 · Apple Silicon macOS

**Block release of the default native NDJSON checker.** An eight-line export containing an ill-typed definition passes at both one and eight workers. Swapping two JSON keys changes the verdict. I isolated the fault to the parallel reader by changing only the reader in a temporary build. The fast evaluator then rejected the same file. The first change I would ship is to route native checks through the strict loader until the two readers agree on the graph they construct.

The source frontend, external replay driver, and native export kernel have different trust boundaries. The false acceptance below concerns `blean native FILE.ndjson`. For this case, `BLEAN_REFERENCE=1` bypasses the faulty reader, and `blean check FILE.ndjson` independently rejects it through Gruszka. The reference shares code with the default path and has its own input-validation gap. Keep stock Lean replay in the verification process.

## 1. Release blocker — the parallel reader changes the declared type

Save the following as `wrong.ndjson`. Every reference to a numbered row points backward.

```jsonl
{"meta":{"exporter":{"name":"lean4export","version":"3.2.0"},"format":{"version":"3.2.0"},"lean":{"githash":"4b0b4e960f459d46bcc702df65fcda065cba602f","version":"4.38.0-rc1"}}}
{"in":1,"str":{"pre":0,"str":"basicDef"}}
{"il":1,"succ":0}
{"ie":0,"sort":1}
{"ie":1,"sort":0}
{"il":2,"succ":1}
{"sort":2,"ie":2}
{"def":{"all":[1],"hints":"opaque","levelParams":[],"name":1,"safety":"safe","type":2,"value":1}}
```

The body is `Prop` (`Sort 0`). Its type is `Type` (`Sort 1`). The declaration requires `Type 1` (`Sort 2`). No proof search or unfolding is involved.

```sh
export PATH="$PWD/.tools:$PWD/.tools/bin:$PATH"
mkdir -p build
blood build --release -o build/blean-review
build/blean-review native -j 1 wrong.ndjson
build/blean-review native -j 8 wrong.ndjson
BLEAN_REFERENCE=1 build/blean-review native -j 1 wrong.ndjson
leanchecker +leanprover/lean4:v4.38.0-rc1 --from-export wrong.ndjson
gruszka wrong.ndjson
```

| Input | Default 1 and 8 | Reference | Lean 4.38.0-rc1 | Gruszka |
|---|---|---|---|---|
| As printed | **Accept** | Reject | Reject | Reject |
| Change only line 7 to `{"ie":2,"sort":2}` | Reject | Reject | Reject | Reject |
| Remove lines 6–7 and use `"type":0` | Accept | Accept | Accept | Accept |

### How expression 2 becomes expression 0

1. [`parse_line`](kernel/load_fast.blood#L105) recognizes the first two expressions. Line 7 starts with `sort`, so it goes into [`others`](kernel/load_fast.blood#L180). That branch does not mark the chunk irregular.
2. [`join_rows`](kernel/load_fast.blood#L421) sends the first two terms to the row builder. It sets `l.exprs.plain = 2` and gives line 7 to the generic [`record`](kernel/load.blood#L277). This function can create terms even though the coordinator has handed term construction to another task.
3. [`expression`](kernel/load.blood#L385) calls [`Store.node`](kernel/store.blood#L330) on the coordinator's empty row vector. It appends `Sort 2` at local index 0. [`Ids.set`](kernel/load.blood#L15) now maps wire ID 2 to local index 0. [`closed`](kernel/load.blood#L394) records 0 as the declaration's type.
4. [The join](kernel/load_fast.blood#L480) replaces that vector with the builder's rows. Row 0 now means `Sort 1`. The remaining loose-variable check succeeds. The evaluator checks a well-typed declaration different from the one supplied.
5. [`check_export`](kernel/check.blood#L289) returns on an empty retry list. A successful first pass never triggers a second read. Even when some tasks require retry, the second pass covers only the selected indices.

This also explains why reducing the worker count has no effect. The two owners of expression IDs exist even with one parser.

**A strict reread can still return a false acceptance.** I appended a valid `extra : Type := Prop` with 129 distinct unused universe parameters. The fast evaluator defers that declaration. With `BLEAN_NOTES=1`, the default run reported `extra: universe parameter limit reached` and then accepted both declarations at 1 and 8 workers. The reference, stock Lean and the strict-loader experiment all rejected `basicDef`. The retry list omits the earlier, incorrectly accepted task.

### Repair and criteria for re-enabling the reader

- **Contain now.** Use `load(b)?` for the first pass. In a throwaway build with this single change, the fast evaluator accepted the valid control, rejected both wrong variants and rejected a misplaced header. This isolates the problem without giving up the evaluator. Re-measure memory and elapsed time before promising the old throughput.
- **Keep each ID space under one owner.** Validate the first record before splitting the remaining input. Give the coordinator a parser limited to metadata and declarations. Keep the dedicated level path. Any other ID-bearing record that misses its specialized parser must abandon the whole fast read and restart from byte zero. An immediate guard against `l.apart && kind != 0` in the generic path would catch this example. A typed distinction between declaration records and row records is harder to regress.
- **Test graph identity.** A test-only walk should compare resolved names, levels, typed nodes, declaration bodies, blocks and task order from both readers. Normalize through child structure because the strict reader interns nodes. Comparing counts or raw internal IDs is insufficient. Include repeated subterms and distinct wire IDs for identical expressions.
- **Test the retry boundary.** Keep the two-declaration variant above as a regression test. Require rejection even when an unrelated task triggers fallback. Until graph equivalence holds, recheck the whole strict graph if a different reader is used on retry.

## 2. Other findings in priority order

### P1 — Make framing and end-of-input checks exact

I applied each edit independently to the six-line valid control above.

| Edit | Default | Reference | Stock Lean and Gruszka |
|---|---|---|---|
| Put the name record before `meta` | Accept | Reject | Reject |
| Append a raw zero byte and `other` before the final newline | Accept | Accept | Reject at byte 97 |
| Add a second `format` member, first 3.1.0 then 3.2.0 | Accept | Accept | Accept |

The first row follows from processing recognized name and term rows outside the header state machine. The second survives the strict-loader workaround. [`peek`](kernel/load.blood#L63) returns zero for both end of slice and an actual byte zero. [The line loop](kernel/load.blood#L234), [record terminator](kernel/load.blood#L269) and [parallel level reader](kernel/load_fast.blood#L409) rely on that sentinel. Skip permitted whitespace, then compare the cursor with the slice length. Test an actual zero byte separately from a valid JSON escape.

The third row is a documentation decision. [`header`](kernel/load.blood#L312) lets the last format win even though [section 7](docs/kernel-design.md#7-reading-and-scheduling) promises duplicate rejection. Document the metadata exception or reject duplicate format selectors explicitly. Both tested external readers accept the duplicate.

### P1 — Distinguish an unsupported primitive from an invalid proof

The hash-verified Arena case `reachability` expects acceptance. Default at `-j 1` and `-j 8` and the reference all return 1 with `String.instInhabited: string literal without String`. The file identifies itself as Lean 4.34.1, export format 3.1.0.

```sh
BLEAN_DIGESTS=1 build/blean-review native .tools/large/reachability.ndjson
```

The diagnostic command intentionally exits 2. It reports `String` digest `ee7df34e49a859e910a8cbf953f64c67f3c0e4e7eeb0c444821d07d84ea6d622`. It is absent from [the pins](kernel/admit.blood#L391). [Admission](kernel/admit.blood#L356) leaves `known.string` unset, and [literal inference](kernel/infer.blood#L29) treats that as a missing type. The design's claim that all large files tried pass needs a qualification.

Keep separate states for absent, present but unrecognized, and validated primitives. A missing required declaration can be an error. If the checker cannot establish the semantics of a present primitive, try ordinary checked reduction where available or decline with the version and primitive name. Produce any new pin from an independently built, trusted Init of the matching version, record the toolchain and generation command, and test an altered dependency alongside the original. Do not learn a pin from the candidate file. Re-run the complete export afterward to detect any additional incompatibilities.

### P1 — Put native NDJSON in the normal test gate

[`make test`](Makefile#L13) runs useful unit and CLI tests. The existing corrupted proof in [`tests/test_cli.py`](tests/test_cli.py#L27) goes to `check`, which [launches Gruszka](main.blood#L121). [`make oracle`](tools/oracle.py#L22) checks source against Lean 4.37 and replays exports externally. [`make arena`](Makefile#L20) tests the older external compatibility path. All can pass with the release blocker present. Only three in-module Blood tests reside under `kernel/`, covering levels and natural numbers.

1. Add the six-line control, both wrong variants, the two framing failures and the existing mutated proof to a network-free CLI suite. Require the exact exit class and the failing declaration where applicable. Exercise default and reference at 1 and 8 workers.
2. Run the native checker on both sides of the source oracle and on the exported scheduler proofs. Add a 4.38 job for format 3.2. Keep both source translation and independent export replay in scope.
3. Add seeded permutations of top-level and nested keys, whitespace, sparse IDs, duplicate IDs, forward row references and rows straddling a 2 MiB boundary. Compare against stock Lean on a version-matched sample. Reject an invalid type even when a permutation induces a slow read.
4. Fix [`tools/fuzz.py`](tools/fuzz.py#L29) to preserve mismatches, crashes and timeouts and to report actual first-pass results. It sets `BLEAN_NOTES` but discards the output. It mutates numeric references, can leave bytes unchanged and currently exits 0 if every discrepancy involves a timeout. I confirmed this with two trials on the control and `--timeout 0`. Treat that run as inconclusive and fail a required gate. Count changed inputs, direct accepts, fallback accepts, rejects, declines and incomplete trials separately.
5. Clear inherited `BLEAN_DIGESTS` and manage `BLEAN_REFERENCE` explicitly per mode in `fuzz.py` and `measure.py`. The driver checks variable presence, so remove it for the default run. Supply a reproducible command to prepare `build/current/good` or use checked-in fixtures for `make fuzz`.

### P1 — Keep operational failures out of kernel verdicts

[`retry_export`](main.blood#L60) treats every LeanOx exit 1 as rejection. I used a stub Gruszka that printed `declined: test` and exited 2, with `BLEAN_LEANOX=/usr/bin/false`. On the valid control the driver printed `rejected: LeanOx` and exited 1. No checker rejected the proof. A negative Arena case scored by exit code alone could receive undeserved credit.

Give each backend a small verdict decoder. Require a complete recognized result for both acceptance and rejection. Return 2 for silence, unexpected text, a signal, or an inconsistent status. Test all of these after an explicit Gruszka decline, including a zero exit with no summary. Keep the current restriction that only a decline can trigger a retry.

### P2 — State the compatibility contract for source and declaration order

- **Source.** With `prelude` on line 1, `def match : Type := Prop` on line 2 passes `blean check`. Lean 4.37 rejects `match` as an identifier. I also reproduced this with `end` and `namespace`. [`identifier`](parser.blood#L96) has a small keyword exclusion list. The generated declaration is well-typed, so export replay cannot detect the source discrepancy. Add paired negative source tests and define which unescaped identifiers the fragment accepts. Preserve the existing tests for grouped binder lifting, erased arguments, opacity and proof irrelevance.
- **Export order.** Starting with the valid control, add the name `B` and an expression for constant `basicDef`. Declare `B : Type := basicDef` immediately before `basicDef : Type := Prop`, with all numbered rows defined before use. Stock 4.38 replay accepts. BLean in both modes and Gruszka reject `B` for an unknown constant. Lean's `Lean/Replay.lean`, `replayConstant` lines 74–77, visits dependencies before adding a declaration. BLean intentionally uses [prefix visibility](kernel/term.blood#L717). Document this narrower contract alongside the known differences. If targeting full replay parity, order complete blocks by dependencies, reject cycles outside permitted blocks, and retain original file positions for diagnostics. Simply exposing all names would invalidate the visibility argument.

### P2 — Bound the work outside the main evaluator

The following are code-review risks. I did not observe a crash or memory exhaustion in the measured runs.

| Area | Why the current limit is incomplete | Improvement and check |
|---|---|---|
| [Parallel input](kernel/load_fast.blood#L445) | Channels are bounded, but the coordinator drains later chunks into `waiting` while one earlier chunk is missing. Parsers continue claiming more work. | Bound issued but uncommitted chunk indices relative to the next ordered join. Allow the earliest outstanding chunk to finish. Delay chunk zero in a test and assert a high-water mark for retained bytes. |
| [Level substitution](kernel/term.blood#L363) and [admission](kernel/admit.blood#L49) | `level_instance` and `put_level` recursively revisit shared children. A compact level DAG can induce much more work than its row count. `never_zero` also traverses without a local budget. | Memoize instantiated levels by substitution and raw level, and cache positivity. Bound traversal and emitted bytes in the existing pin format. Changing its serialization would require versioned pin regeneration. |
| [Case recognition](kernel/value_cases.blood#L25) | `cases_of` records a result after recursion. `c != d` rules out a self-edge. [`find`](kernel/value.blood#L937) uses the outer task's visibility limit, which need not decrease during this walk. Earlier declarations can still be awaiting validation. | Require `c < d` on a definition-to-definition edge or maintain an in-progress state. Fall back to ordinary reduction on uncertainty. Test invalid chains and long valid wrappers at several worker counts. |
| [Parameter checks](kernel/induct.blood#L465) | The pairwise duplicate scan is repeated in [the reference](kernel/check.blood#L66). [The fast path](kernel/value.blood#L1001) runs it before discovering the 128-parameter limit. | Build a name-to-position map once for large lists, reuse it for level lookup and charge the work. Keep a small-list path if measured faster. |
| [Native workers](kernel/check.blood#L253) | Each checking thread requests a 2 GiB stack reservation. At 256 workers and enough tasks that is 512 GiB of virtual address space, distinct from resident memory. The reader also forks builder and indexing tasks even at `-j 1`. | Report actual worker counts and creation failures. Move deep walks to explicit stacks, then measure smaller reservations. Document the different meanings of `-j` for source, reading and checking. |

## 3. What to preserve and improve in the architecture

The current [kernel design](docs/kernel-design.md) implements much of the [first review](ASTRA-REVIEW1.md) and several proposals from the [Rust comparison](LEAN-KERNEL-ARENA-RUST-LEADERS.md). Preserve the following choices.

- **Keep a readable reference.** The split between [checked and inferred types](kernel/infer.blood#L8), explicit declaration visibility, [block checking](kernel/induct.blood#L367) and [recursor reconstruction](kernel/induct.blood#L629) gives reviewers places to test each rule independently. Keep the correction to my first review about binder annotations in supplied recursors. Add fixtures for the accepted annotation change and the rejected extra `let`. Track the separate nested-family merging difference in section 8.
- **Keep the immutable store and worker-local values.** Flat applications, sparse environments, bounded argument probes and declaration-derived [proof skipping](kernel/value_convert.blood#L217) fit Blood's ownership model. Test each positive shortcut against a fresh reference with equal and unequal arguments, changes of universe context and caches warmed by previous declarations. Repeat around the 30,000-value reset. The proof masks and case shapes outlive ordinary values, so document exactly why their keys are independent of a session.
- **Keep admission explicit.** Checking recursive equations with the operation disabled and pinning complex dependencies are valuable distinctions. Maintain an inventory of each primitive, allowed versions, dependencies, fallback behavior, known positive fixtures and changed-definition negatives. Give the fast and reference literal paths one shared classification for unsupported versions.
- **Retain the source scheduler proof with a precise scope.** [`Schedule.lean`](proofs/Schedule.lean) covers arithmetic for [groups of 256 source declarations](nbe.blood#L351). The [export scheduler](kernel/check.blood#L168) uses runs of 32, cancellation, a sorted retry selection and an earliest-failure index. Test coverage and uniqueness of the union of successes and retries, and race multiple errors against declines. Assert both exit class and earliest diagnostic. The present proof does not cover those properties.

### Performance priorities after correctness

1. **Measure every phase.** [`check_export`](kernel/check.blood#L289) stops its printed timer before a potential strict reread and reference pass. [`main`](main.blood#L117) writes notes only on success. Record read mode, admission time, task counts by evaluator, retries, second read, reference time, total process time and peak resident memory even for failures. [`measure.py`](tools/measure.py#L105) measures wall time, but its `retry` field detects external LeanOx retries only.
2. **Measure the long tail.** My eight-worker release run spent 22.7 seconds on `perf/unit-like-eta-fail` with just 68 declarations. Mathlib took 17.0 seconds for 838,926 declarations. Profile per-declaration conversion work, repeated negative comparisons and the largest live tables on the former. For `perf/discarded-argument-chain`, locate the first recursive limit and convert that traversal to an explicit stack while preserving type checking of discarded arguments. Keep the huge-power case bounded and seek a size-based decision before constructing the number.
3. **Track time and memory together.** The design reports 6.0 GB peak for Mathlib and a 0.9 GB saving for a slower 24-byte row. Keep the 32-byte default while testing a memory-constrained configuration and selective cold side tables. Compare identical inputs and release flags with paired alternating runs. Train PGO separately, record the training export and evaluate on held-out exports. The single-run figures here include other machine activity and cannot rank implementations.

## 4. Evidence and coverage

I reviewed the four existing commits and the modified and untracked sources present during the review, including the 18 Blood files under `kernel/`, the source parser, evaluator and exporter, CLI, proof, tests, build and measurement tools and design notes. I used a separate copy for builds and experiments because the reader changed during review. I repeated the main checks after the change. The reviewed [parallel loader](kernel/load_fast.blood) had SHA-256 `07e790cecc8104184641da847847121e2e7e587a51497537571e830b18e3f5cf`. The base commit alone does not contain the new kernel.

| Check | Observed result |
|---|---|
| `make test` and `make oracle` | 16 Blood tests and 5 CLI tests passed. Lean 4.37 compiled the examples and scheduler proof. The example kernel digests matched and external replay passed. |
| Additional native replay of oracle artifacts | Both native modes accepted each stock and BLean example export, plus the 1,602-declaration scheduler export at 1 and 8 workers. |
| 492 small Arena files at 1 and 8 workers | Identical verdicts on every file. 257 correct accepts, 233 correct rejects, 2 declines per run. |
| 9 additional hash-matched Arena files at 8 workers | 8 correct accepts and 1 false rejection. The separate `cslib` run accepted 488,623 declarations. |
| **Aggregate at 8 workers** | **498 correct of 501 tested, 2 declines, 1 wrong rejection.** The false acceptance in section 1 is outside this corpus. |
| Four `tools/deep.py` exports | Default at 8, reference at 1 and stock 4.38 accepted five declarations each at 63, 64, 127 and 270 binders, using seed 1 and 60 lets. |
| 60 generated universe comparisons | For 3, 64, 65 and 128 parameters all 48 results agreed with stock 4.38. With 129 parameters four agreed and eight declined in both BLean modes. Lean accepted five of those eight and rejected three. |

The universe tests checked `def U : Sort (succ a) := Sort b` with level parameters, using the first, penultimate and last parameters. The twelve pairs per width included distribution of `imax` over a maximum on either side, nested `imax`, successor distribution, zero and unequal controls. For example, `imax u (max v w)` agrees with `max (imax u v) (imax u w)`, while `imax (succ u) u` differs from `succ u` at zero. [The shared two-word guard](kernel/level.blood#L68) also limits [reference canonicalization](kernel/term.blood#L392). A reference retry can succeed when the high parameter is unused. Add a sparse guard representation for large indices on the reference path and retain the two-word common case. These spot checks leave the general canonicalization argument open.

The cached Arena revision was `dd49b66306ea18da831673974ae7132a4054e834`, archive SHA-256 `2b0c93b0baf639b443901399035ee222e186f2b8973ce5d16c2065198a9a9f79`. The measured large files were Init, Std, Cedar, con-leche, Mathlib, both `perf` cases, reachability and cslib. I verified the additional `cslib` file against the manifest outside `.tools/large`. `navier-stokes-euler` was unavailable, leaving one scored case untested. The declines were `bugs/nat-pow-huge` (expected reject, literal size limit) and `perf/discarded-argument-chain` (expected accept, recursion limit). Keep declines visible even when the non-full measurement command returns zero.

## 5. Suggested landing order

1. **First change** — Disable the parallel reader by default, fix framing, and add the minimized CLI fixtures. Require the same verdicts for both key orders at both worker counts.
2. **Second change** — Separate unknown primitive versions from invalid declarations, validate the older String implementation independently and restore `reachability` coverage. Tighten backend verdict parsing and timeout accounting.
3. **Third change** — Re-enable parallel reading only after cross-reader graph comparisons and retry tests pass. Run the pinned native corpus at two widths and publish every missing, declined and incorrect case.
4. **Then consolidate.** [`reader.blood`](reader.blood#L205) defines `read_export` with no caller. Isolate that prototype and its specialized inductive and instantiation code after tracing shared source dependencies. Keep the source evaluator's live uses of root-level `levels.blood`. Update [README](README.md), [the overview](docs/design.md) and [benchmarks](BENCHMARKS.md) with the actual command matrix, backend versions, limits, and separate source, external and native results. Commit the new kernel, design and test tools together with the Makefile changes so a clean checkout can reproduce the review.
