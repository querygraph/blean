"""Interleave full checks of the same export on one host. Fail on any nonacceptance."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import statistics
import subprocess
import time


def timed(cmd, accepts):
    start = time.perf_counter()
    run = subprocess.run(cmd, text=True, capture_output=True)
    elapsed = time.perf_counter() - start
    if run.returncode or not accepts(run):
        raise SystemExit(f"{cmd} failed ({run.returncode})\n{run.stdout}\n{run.stderr}")
    return elapsed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    parser.add_argument("-j", type=int, default=8)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--leanox")
    parser.add_argument("--slean", help="path to slean-kcheck")
    args = parser.parse_args()
    if not 1 <= args.j <= 256 or args.runs < 1:
        parser.error("need 1..256 workers and at least one run")
    os.environ.pop("BLEAN_LEANOX", None)
    file = args.export.resolve(strict=True)
    with file.open("rb") as stream:
        digest = hashlib.sha256()
        for buf in iter(lambda: stream.read(1 << 20), b""):
            digest.update(buf)
    print(file.name, file.stat().st_size, digest.hexdigest(), f"workers={args.j}", flush=True)
    jobs = str(args.j)
    kernel = os.environ.get("BLEAN_GRUSZKA", "gruszka")
    print("kernel", shutil.which(kernel), flush=True)
    full = lambda r: r.stdout.strip() == "accepted"
    driver = ["./blean", "check", "-j", jobs, file]
    cases = [("BLean", driver, full)]
    if file.suffix == ".ndjson":
        cases.append(("Gruszka", [kernel, file, jobs], full))
        if args.leanox:
            cases.append(("LeanOx", [args.leanox, "check", "-j", jobs, file],
                          lambda r: " declarations, 0 errors," in r.stderr))
        if args.slean:
            cases.append(("slean", [args.slean, file, "-j", jobs],
                          lambda r: "accepted" in (r.stdout + r.stderr)))
    samples = {name: [] for name, *_ in cases}
    for _ in range(args.runs):
        for name, cmd, accepts in cases:
            seconds = timed(cmd, accepts)
            samples[name].append(seconds)
            print(f"{name:10s} {seconds:.3f} s", flush=True)
        cases = cases[1:] + cases[:1]
    for name, runs in samples.items():
        print(f"{name:10s} median {statistics.median(runs):.3f} s")


if __name__ == "__main__":
    main()
