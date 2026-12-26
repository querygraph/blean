"""Compare kernel-relevant declarations, including proof bodies, with Lean."""
import json
import re
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def run(*args, **kwargs):
    subprocess.run(args, check=True, **kwargs)


def native(export):
    """Both of BLean's own kernels, at two widths."""
    for extra in ({}, {"BLEAN_REFERENCE": "1"}):
        for jobs in ("1", "8"):
            run("./blean", "native", "-j", jobs, export, env=dict(os.environ, **extra))


def main():
    prefix = subprocess.check_output(["lean", "--print-prefix"], text=True).strip()
    exporter = Path(prefix) / "bin/leanexport"
    with TemporaryDirectory() as tmp:
        out = Path(tmp)
        env = dict(os.environ, LEAN_PATH=tmp)
        for source in sorted(Path("examples").glob("*.lean")):
            print(source, flush=True)
            ours = out / "native.ndjson"
            stock = out / "stock.ndjson"
            with ours.open("wb") as f:
                run("./blean", "export", source, stdout=f)
            # The examples are independent of Init. Export the selected
            # declarations with their transitive dependencies on both sides.
            names = re.findall(r"^(?:def|theorem|axiom|opaque) (\w+)", source.read_text(), re.M)
            emitted = [r["str"]["str"] for r in map(json.loads, ours.read_text().splitlines())
                       if "in" in r]
            if not names or names != emitted:
                raise SystemExit(f"declaration order mismatch: {names} vs {emitted}")
            run("lean", "-o", out / (source.stem + ".olean"), source)
            with stock.open("wb") as f:
                run(exporter, source.stem, "--", *names, env=env, stdout=f)
            run("susz", "digest", stock, ours, "--kernel")
            run("leanchecker", "--from-export", ours)
            for export in (stock, ours):
                native(export)
            run("./blean", "check", stock)
            run("./blean", "check", ours)
            if os.environ.get("BLEAN_LEANOX"):
                run(os.environ["BLEAN_LEANOX"], "check", ours)
            if os.environ.get("BLEAN_SLEAN"):
                run(os.environ["BLEAN_SLEAN"], ours)

        run("lean", "-o", out / "Schedule.olean", "proofs/Schedule.lean")
        proof = out / "proof.ndjson"
        with proof.open("wb") as f:
            run(exporter, "Schedule", "--", "BLean.coverage", "BLean.disjoint",
                "BLean.bounded", "BLean.ordered", env=env, stdout=f)
        for jobs in ("1", "8"):
            run("./blean", "check", "-j", jobs, proof)
        native(proof)


if __name__ == "__main__":
    main()
