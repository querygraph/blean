"""Print the PINS lines of kernel/admit.blood that a Lean version needs.

    python3 tools/pins.py --binary ./blean INIT.ndjson

INIT.ndjson must be Init as exported from an official toolchain of that
version, never a file that is to be checked:

    LEAN_PATH=$(lean --print-prefix)/lib/lean lean4export Init > INIT.ndjson
"""
import argparse, json, os, pathlib, subprocess, sys

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("--binary", default="./blean")
p.add_argument("init", nargs="+")
a = p.parse_args()
known = (pathlib.Path(__file__).parent.parent / "kernel/admit.blood").read_text()
for path in a.init:
    with open(path) as f:
        print("//", json.loads(f.readline())["meta"]["lean"])
    # This mode exits with 2, so that it is never taken for a verdict.
    r = subprocess.run([a.binary, "native", path], capture_output=True, text=True,
                       env=dict(os.environ, BLEAN_DIGESTS="1"))
    if r.returncode != 2 or not r.stdout:
        sys.exit(r.stderr or "no digests")
    for line in r.stdout.splitlines():
        name, digest = line.split(" ", 1)
        if len(digest) != 64:
            sys.exit(line)
        row = f'("{name}", "{digest}"),'
        print("   ", row, "" if row not in known else "// known")
