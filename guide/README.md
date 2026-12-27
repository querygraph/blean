# BLean
## Building a Lean proof checker in Blood

By [Alexy Khrabrov](https://chiefscientist.org/) · First Pair Press · December 2026

A ticket, a ferry and a proof checker that once said yes too often. Start with [one byte](01-one-byte.md). If you are here to try the experiments, start with [the lab](22-lab.md).

The [First Pair edition](https://firstpair.org/books/blean/) uses this branch. The source edition includes the checker at [`beabaa8`](https://github.com/querygraph/blean/tree/beabaa8e0a30fe6e4d785789e16dcd253630f4cd), which uses Blood 0.0.23. The book follows it through [the 0.0.25 submission](https://github.com/querygraph/blean/tree/dc7cb614e4ab6fa9d36339ab6011252782ea0961). Chapter 22 builds the earlier Arena revision and the new submission in separate directories. Use that procedure to compare the three. Each of the older revisions has known limits. Use official Lean for an independent judgment.

### Check the edition offline

From the repository root with Python 3.11 or later, run

```sh
python3 guide/verify.py
```

Read `guide/book/build/blean.md` for the assembled manuscript with all code listings. Its relative image paths resolve from `guide/book`. Use the [edition builder](../FIRSTPAIR.md) to read the diagrams in context.

The verifier checks the pinned inputs, expands listings, recomputes tables and checks the recorded observations. To execute the provers again follow Chapter 22. Keep new runs under `build` so they can be compared with the original evidence.

| For this question | Open |
|:--|:--|
| Which input did the checker see? | [Ticket](data/ticket.ndjson) and [single-byte change](lab/alter.py) |
| Did normal and reference checks agree with Lean? | [Six BLean configurations and official Lean](lab/replay.py) |
| What did an arithmetic operation mean? | [Eight exports](lab/addition.py) |
| Did a version change affect a verdict? | [Three revisions, two collections](lab/versions.py) |
| Which process used fewer instructions? | [Submission comparison](data/submission.json) |
| What was the public result? | [Dated Arena capture](data/arena.json) and [the successful Mathlib rows](data/arena.csv) |
| Can one ferry rule work in three languages? | [Lean](lab/Ferry.lean), [Blood](lab/ferry-client.blood.txt), [Rattle](lab/ferry-client.rt) |
| What do we recheck on a change? | [Record](lab/continuous.py), [compare](lab/compare.py), [history](lab/history.py) |

The BLean checker and example code use the terms of the [repository license](../LICENSE). The text, illustrations and design are copyright 2026 Alexy Khrabrov. Keep the attribution and source information with any archived measurements.
