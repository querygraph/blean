"""Next to a side that is stuck, a comparison must not count down a number.

    p = Nat.rec x (fun _ ih => ih + x) 1000000

`p + x` is no number, since x is a variable, but whoever tries arithmetic goes
through a million additions to see that. Lean does not try there. Unfolding `+`
once gives the other side, so the fast kernel must settle this by itself.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_sets import Export, toolchain


def counted(base, swap, wrong):
    e = Export(base)
    nat, add = e.nat, e.const("Nat.add")
    unfolded = next(r["def"]["value"] for r in base if r.get("def", {}).get("name") == e.ids["Nat.add"])
    x, y = e.var(1), e.var(0)
    step = e.lam(nat, e.lam(nat, e.app(add, e.var(0), e.var(3))))
    p = e.app(e.const("Nat.rec", e.one), e.lam(nat, nat), x, step, e.expr(natVal="1000000"))
    a, b = e.app(add, p, x), e.app(unfolded, p, y if wrong else x)
    if swap:
        a, b = b, a
    e.decl("counted", e.pi(nat, e.pi(nat, e.eq(nat, a, b))), e.lam(nat, e.lam(nat, e.refl(nat, a))), "thm")
    return e.data()


class Stuck(unittest.TestCase):
    def compare(self, version):
        base, checker = toolchain(version)
        clean = {k: v for k, v in os.environ.items() if not k.startswith("BLEAN_")}
        blean = clean.get("BLEAN") or "./blean"
        with tempfile.TemporaryDirectory() as folder:
            for swap, wrong in ((False, False), (True, False), (False, True), (True, True)):
                path = Path(folder) / f"{version}-{swap}-{wrong}.ndjson"
                path.write_bytes(counted(base, swap, wrong))

                def run(*cmd, **more):
                    return subprocess.run([*cmd, path], env=dict(clean, **more), capture_output=True,
                                          text=True, timeout=30)

                with self.subTest(version=version, swap=swap, wrong=wrong):
                    if checker:
                        self.assertEqual(run(checker, "--from-export").returncode, int(wrong))
                    for more in ({}, {"BLEAN_REFERENCE": "1"}):
                        r = run(blean, "native", "-j", "1", BLEAN_NOTES="1", **more)
                        self.assertEqual(r.returncode, int(wrong), r.stderr)
                        if not more:
                            self.assertIn(f" tasks, {int(wrong)} left", r.stderr)
                        self.assertNotIn("limit", r.stderr)

    def test_lean_437(self):
        self.compare("37")

    def test_lean_438(self):
        self.compare("38")


if __name__ == "__main__":
    unittest.main()
