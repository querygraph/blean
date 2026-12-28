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


# Astra. The fast kernel cannot reject, but once the first definition
# looks wrong, it can ask the reference kernel before doing 2^23 additions.
def later(base, early, late):
    e = Export(base)
    n, b = e.nat, e.var
    e.decl("early", n, n if early else e.zero, "def")
    unary = e.pi(n, n)
    inc = e.decl("inc", unary, e.lam(n, e.app(e.const("Nat.add"), b(0), e.expr(natVal="1"))), "def")
    twice = e.lam(n, e.lam(unary, e.lam(n, e.app(b(1), e.app(b(1), b(0))))))
    depth = 23 if early else 4
    f = e.app(e.const("Nat.rec", e.one), e.lam(n, unary), inc, twice, e.expr(natVal=str(depth)))
    rhs = e.expr(natVal=str((1 << depth) + int(late)))
    e.decl("later", e.eq(n, e.app(f, e.zero), rhs), e.refl(n, rhs), "thm")
    return e.data()


class Stuck(unittest.TestCase):
    def test_later(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith("BLEAN_")}
        blean = env.get("BLEAN") or "./blean"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "later.ndjson"
            for version in ("37", "38"):
                base, checker = toolchain(version)
                for early, late in ((True, False), (False, True), (False, False)):
                    path.write_bytes(later(base, early, late))
                    want = int(early or late)
                    if checker:
                        r = subprocess.run([checker, "--from-export", path], capture_output=True, timeout=10)
                        self.assertEqual(r.returncode, want, r.stderr)
                    for jobs in ("1", "2", "8"):
                        with self.subTest(version=version, early=early, late=late, jobs=jobs):
                            r = subprocess.run([blean, "native", "-j", jobs, path], env=dict(env, BLEAN_NOTES="1"),
                                               capture_output=True, text=True, timeout=10)
                            self.assertEqual(r.returncode, want, r.stderr)
                            if want:
                                self.assertIn("blean: early:" if early else "blean: later:", r.stderr)
                            if early and jobs == "1":
                                # The definition, its successor and the proof were all left.
                                # The strict pass settles the first one and can stop.
                                self.assertIn(" tasks, 3 left,", r.stderr)
                                self.assertIn("reference kernel: 1 tasks,", r.stderr)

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
