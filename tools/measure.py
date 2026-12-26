"""Replay the Lean Kernel Arena with SHA-256 verification before the timer starts."""
import argparse
from collections import Counter
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import time
import urllib.request


def fetch(folder, name):
    path = folder / name
    if not path.exists():
        with urllib.request.urlopen("https://arena.lean-lang.org/" + name, timeout=90) as src:
            data = src.read()
        path.write_bytes(data)
    return path.read_bytes()


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1 << 20), b""):
            result.update(chunk)
    return result.hexdigest()


def inputs(folder, large, full):
    meta = json.loads(fetch(folder, "results.json"))
    archive = fetch(folder, "lean-arena-tests.tar.gz")
    print(meta["meta"]["git_revision"], hashlib.sha256(archive).hexdigest(), flush=True)
    tests = {t["name"]: t for t in meta["tests"] if t["outcome"] in ("accept", "reject")}
    if len(tests) != sum(t["outcome"] != "either" for t in meta["tests"]):
        raise SystemExit("duplicate name or unknown outcome")
    seen = set()
    with tarfile.open(fileobj=io.BytesIO(archive)) as bundle:
        for entry in bundle:
            if not entry.isfile() or not entry.name.endswith(".ndjson"):
                continue
            group, name = entry.name.removesuffix(".ndjson").split("/", 1)
            want = {"good": "accept", "bad": "reject"}[group]
            data = bundle.extractfile(entry).read()
            if (name in seen or name not in tests or tests[name]["outcome"] != want or
                    hashlib.sha256(data).hexdigest() != tests[name]["sha256"]):
                raise SystemExit(f"archive and results disagree for {entry.name}")
            seen.add(name)
            yield name, want, data
    if not seen:
        raise SystemExit("empty corpus")
    if large is None and not full:
        return
    large = large or Path(".tools/large")
    missing = []
    for name in sorted(tests.keys() - seen):
        path = large / (name + ".ndjson")
        if not path.is_file():
            missing.append(name)
            continue
        if digest(path) != tests[name]["sha256"]:
            raise SystemExit(f"hash mismatch for {path}")
        yield name, tests[name]["outcome"], path.resolve()
    if missing:
        message = "missing " + ", ".join(missing)
        if full:
            raise SystemExit(message)
        print(message, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, default=Path("build/arena-live"))
    parser.add_argument("--mode", choices=["native", "check", "combined"], default="native")
    parser.add_argument("--jobs", type=int, default=8)
    parser.add_argument("--binary", default="./blean")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--large", type=Path, help="also replay available large inputs from this directory")
    parser.add_argument("--reference", action="store_true", help="use only the reference kernel")
    parser.add_argument("--extract", type=Path, help="write the small cases to this directory and stop")
    parser.add_argument("--full", action="store_true", help="require every scored test and zero declines")
    args = parser.parse_args()
    if not 1 <= args.jobs <= 256:
        parser.error("--jobs must be in 1..256")
    args.corpus.mkdir(parents=True, exist_ok=True)
    cases = sorted(inputs(args.corpus, args.large, args.full))
    if args.extract:
        for name, want, data in cases:
            if isinstance(data, bytes):
                path = args.extract / {"accept": "good", "reject": "bad"}[want] / (name + ".ndjson")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
        print("wrote", args.extract)
        return
    # What is measured depends on the arguments alone.
    env = {k: v for k, v in os.environ.items()
           if k not in ("BLEAN_DIGESTS", "BLEAN_REFERENCE", "BLEAN_NOTES", "BLEAN_COMPARE_READERS")}
    if args.reference:
        env["BLEAN_REFERENCE"] = "1"
    if args.mode != "combined":
        env.pop("BLEAN_LEANOX", None)
    elif not env.get("BLEAN_LEANOX"):
        env["BLEAN_LEANOX"] = str(Path(".tools/leanox").resolve(strict=True))
    mode = "native" if args.mode == "native" else "check"
    results = []
    counts = Counter()
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "input.ndjson"
        cmd = [args.binary, mode, "-j", str(args.jobs), path]
        for name, want, data in cases:
            if isinstance(data, bytes):
                path.write_bytes(data)
            else:
                path.symlink_to(data)
            start = time.perf_counter()
            try:
                p = subprocess.run(cmd, capture_output=True, timeout=1800 if isinstance(data, Path) else 120, env=env)
                code = p.returncode
                diag = (p.stdout + p.stderr).decode(errors="replace").strip()
            except subprocess.TimeoutExpired:
                code, diag = -1, "timeout"
            elapsed = time.perf_counter() - start
            path.unlink()
            verdict = {0: "accept", 1: "reject", 2: "decline"}.get(code, "error")
            if verdict == want:
                status = "correct"
            elif verdict in ("decline", "error"):
                status = verdict
            else:
                status = "wrong"
            counts[status] += 1
            if isinstance(data, Path):
                print(name, verdict, f"{elapsed:.3f} s", flush=True)
            if status in ("wrong", "error"):
                print(status, name, diag[:200], flush=True)
            results.append(dict(test=name, expected=want, verdict=verdict, status=status,
                                seconds=elapsed, retry="trying LeanOx" in diag, diagnostic=diag[:500]))
    scope = "full" if args.full else "available" if args.large else "archive"
    out = args.out or args.corpus / f"{args.mode}-{args.jobs}-{scope}.json"
    out.write_text(json.dumps(results, indent=2) + "\n")
    for x in results:
        if x["status"] == "decline":
            print("declined", x["test"], "expected", x["expected"] + ":", x["diagnostic"][:120])
    print(args.mode + (" reference" if args.reference else ""), args.jobs, len(cases), dict(counts), "retries", sum(x["retry"] for x in results),
          "wall seconds", round(sum(x["seconds"] for x in results), 3), flush=True)
    raise SystemExit(int(bool(counts["wrong"] or counts["error"] or (args.full and counts["decline"]))))


if __name__ == "__main__":
    main()
