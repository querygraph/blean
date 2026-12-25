"""Time parsing and native checking, including process startup and file I/O."""
import argparse
import random
import statistics
import subprocess
import time
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("source", type=Path)
parser.add_argument("--runs", type=int, default=9)
parser.add_argument("--jobs", type=int, nargs="+", default=[1, 8])
parser.add_argument("--binary", type=Path, nargs="+", default=[Path("blean")])
args = parser.parse_args()
if args.runs < 1:
    parser.error("need at least one run")
cases = [(path, j) for path in args.binary for j in args.jobs]
samples = {case: [] for case in cases}
expected = None
order = random.Random(0)
for i in range(args.runs + 1):
    order.shuffle(cases)
    for path, jobs in cases:
        start = time.perf_counter()
        result = subprocess.check_output([path.resolve(), "native", "-j", str(jobs), args.source],
                                         text=True).strip()
        elapsed = time.perf_counter() - start
        if expected is None:
            expected = result
            print(result)
        if result != expected or not result.startswith("checked "):
            raise SystemExit(f"disagreeing runs: {expected!r} vs {result!r}")
        if i:
            samples[path, jobs].append(elapsed)
for (path, jobs), measurements in samples.items():
    print(f"{path} -j {jobs} median {statistics.median(measurements):.4f} s"
          f"  min {min(measurements):.4f}  max {max(measurements):.4f}")
