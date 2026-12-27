"""The first of several identical obligations must still be checked.

Astra (Codex). Reuses the offline 4.37 and 4.38 examples of test_sets.
"""
from pathlib import Path
import tempfile
import unittest

from test_binders import telescope
from test_sets import Export, check, toolchain


def repeated(base, case, count):
    e = Export(base)
    if case in ("universe", "missing universe"):
        telescope(e, "first", 2, "universe")
        telescope(e, "second", 2, "universe")
        if case == "missing universe":
            e.rows[-2]["def"]["levelParams"] = []
        return e.data()
    if case == "proof" or case == "bad proof":
        ty = e.eq(e.nat, e.zero, e.zero)
        proof = e.refl(e.nat, e.zero) if case == "proof" else e.zero
        e.decl("first", ty, proof, "thm")
        e.decl("second", ty, proof, "thm")
        return e.data()
    body = e.nat if case in ("bad first", "unsafe", "partial") else e.zero
    e.decl("first", e.nat, body, "def")
    if case in ("unsafe", "partial"):
        e.rows[-2]["def"]["safety"] = case
    for i in range(count):
        e.decl(f"aux{i}", e.nat, body, "def")
    kind = "thm" if case == "kind" else "def"
    ty = e.expr(sort=e.one) if case == "type" else e.nat
    if case == "value":
        body = e.nat
    e.decl("second", ty, body, kind, abbrev=True)
    return e.data()


class Repeats(unittest.TestCase):
    def test_obligations(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "repeats.ndjson"
            for version in ("37", "38"):
                base, checker = toolchain(version)
                cases = ("same", "proof", "universe", "bad first", "unsafe", "partial",
                         "type", "value", "kind", "missing universe", "bad proof")
                for case in cases:
                    for count in ((0, 8192) if case in ("same", "bad first") else (0,)):
                        with self.subTest(version=version, case=case, count=count):
                            path.write_bytes(repeated(base, case, count))
                            lean, results = check(path, checker)
                            want = int(case not in ("same", "proof", "universe"))
                            if lean:
                                self.assertEqual(lean[0], want, lean)
                            for mode, r in results.items():
                                self.assertEqual(r[0], want, (mode, r))
                                if case in ("bad first", "bad proof"):
                                    self.assertIn("first:", r[1] + r[2], (mode, r))


if __name__ == "__main__":
    unittest.main()
