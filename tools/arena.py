"""Check LeanOx's pinned subset of Lean Kernel Arena in file order."""
import argparse
import hashlib
import io
from pathlib import Path
import subprocess
import tarfile
import tempfile
import urllib.request

REV = "8fb200b2362621b0822d07e71c4e8b8c3dc81dac"
URL = f"https://raw.githubusercontent.com/querygraph/leanox/{REV}/test/data/arena.tar.gz"
SHA = "318b02aa64b7c74f73dccd7a692e85021f6bc8d566a9e141d1b47f37de8e72ea"


def cases(archive):
    if not archive.exists():
        with urllib.request.urlopen(URL, timeout=30) as response:
            data = response.read()
    else:
        data = archive.read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA:
        raise SystemExit("unexpected LeanOx fixture archive checksum")
    if not archive.exists():
        archive.parent.mkdir(parents=True, exist_ok=True)
        archive.write_bytes(data)
    with tarfile.open(fileobj=io.BytesIO(data)) as bundle:
        for member in bundle:
            if member.isfile() and member.name.endswith(".ndjson"):
                want = {"good": 0, "bad": 1}[member.name.split("/")[0]]
                yield member.name, want, bundle.extractfile(member).read()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, nargs="+", default=[1, 8])
    parser.add_argument("--archive", type=Path, default=Path("build/arena.tar.gz"))
    args = parser.parse_args()
    tests = list(cases(args.archive))
    if len(tests) != 401:
        raise SystemExit(f"expected 401 exports, got {len(tests)}")
    failed = 0
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "case.ndjson"
        for jobs in dict.fromkeys(args.jobs):
            right = [0, 0]
            retries = 0
            for name, want, data in tests:
                path.write_bytes(data)
                try:
                    run = subprocess.run(["./blean", "check", "-j", str(jobs), path],
                                         timeout=60, capture_output=True, text=True)
                except subprocess.TimeoutExpired:
                    print(f"{name} timed out")
                    failed += 1
                    continue
                retries += "trying LeanOx" in run.stderr
                if run.returncode == want:
                    right[want] += 1
                else:
                    print(f"{name} expected {want}, got {run.returncode}",
                          run.stdout.strip(), run.stderr.strip())
                    failed += 1
            print(f"-j {jobs}  {right[0]}/202 accepted  {right[1]}/199 rejected  {retries} LeanOx retries")
    raise SystemExit(int(failed != 0))


if __name__ == "__main__":
    main()
