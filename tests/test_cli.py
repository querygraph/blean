import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


def run(*args, status=0, env=None):
    child = subprocess.run(["./blean", *args], capture_output=True, text=True,
                           env=env, timeout=30)
    if child.returncode != status:
        raise AssertionError(f"{args}: expected {status}, got {child.returncode}\n"
                             f"{child.stdout}{child.stderr}")
    return child.stdout


class DriverTests(unittest.TestCase):
    def test_source_and_replay(self):
        for name in ("Core", "Assumptions"):
            path = Path("examples") / f"{name}.lean"
            self.assertIn("(Blood)", run("native", path))
            self.assertEqual(run("check", path), "accepted\n")
            export = run("export", path)
            self.assertEqual(export, run("export", path))
            for line in export.splitlines():
                json.loads(line)

    def test_mutated_proof(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad proof.ndjson"
            rows = list(map(json.loads, run("export", "examples/Core.lean").splitlines()))
            proof = next(row["thm"] for row in reversed(rows) if "thm" in row)
            proof["value"] = proof["type"]
            path.write_text("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows))
            self.assertIn("rejected:", run("check", path, status=1))

    def test_susz_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "core.ndjson"
            packed = path.with_suffix(".susz")
            path.write_text(run("export", "examples/Core.lean"))
            subprocess.run(["susz", "pack", path, packed], capture_output=True, check=True)
            self.assertEqual(run("check", "-j", "2", packed), "accepted\n")

    def test_source_errors_have_no_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "False.lean"
            for text in ("theorem fake (P : Prop) (Q : Prop) (p : P) : Q := p",
                         "def x : Type := Prop /- unclosed", "def x : Type := x",
                         "axiom X : Type\ndef X : Type := Prop"):
                source.write_text(text)
                self.assertEqual(run("export", source, status=1), "")
                run("check", source, status=1)
            source.write_text("axiom X : " + "(" * 220 + "Type" + ")" * 220)
            run("native", source, status=2)

    def test_native_is_standalone_and_replay_fails_closed(self):
        source = "examples/Core.lean"
        with tempfile.TemporaryDirectory() as tmp:
            missing = str(Path(tmp) / "missing")
            for backend in (missing, "/usr/bin/true", "/usr/bin/false"):
                env = dict(os.environ, BLEAN_GRUSZKA=backend)
                self.assertIn("(Blood)", run("native", source, env=env))
                run("check", source, status=2, env=env)
        run("check", "--only=foo.ndjson", status=2)
        run("check", "-j", "0", source, status=2)
        run("check", "-j", "257", source, status=2)
        run("check", "does-not-exist.ndjson", status=2)
        run("export", "input.ndjson", status=2)


if __name__ == "__main__":
    unittest.main()
