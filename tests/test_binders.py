"""Check sharing of initial Pi and lambda domains, including across declarations.

Written by Astra (Codex). Reuse test_sets' two small, self-contained exports.
The matching Lean installation supplies an additional oracle when present.
"""
from pathlib import Path
import tempfile
import unittest

from test_sets import Export, check, toolchain


def telescope(e, name, n, case):
    # (A : Type) (x₁ ... xₙ : A) : A := x₁. The type refers to A through
    # every binder. Its body reads just one x, possibly beyond mask bit 63.
    first = e.expr(sort=e.one)
    domains = [first] + [e.var(i) for i in range(n)]
    params = []
    kind = "def"
    ty, value = e.var(n), e.var(n - 1)
    if case.startswith("universe"):
        level = next(r for r in e.rows if "param" in r)
        domains[0] = e.expr(sort=level["il"])
        params = [level["param"]]
    if case == "proof":
        domains[0] = e.expr(sort=0)
        kind = "thm"
    lambdas = domains.copy()
    if case in ("wrong result", "universe mismatch"):
        value = e.var(n)
    elif case == "wrong theorem":
        kind = "thm"
    elif case == "bad domain":
        domains[-1] = lambdas[-1] = e.zero
    elif case == "different":
        lambdas[-1] = first
    elif case == "equivalent":
        # The domains agree after a let, but their expression ids differ.
        lambdas[-1] = e.let(e.nat, e.zero, e.var(n))
    elif case in ("tail", "bad tail"):
        lambdas.pop()
        arg = e.nat if case == "bad tail" else e.var(n)
        value = e.let(e.nat, e.zero, e.lam(arg, e.var(0)))
    elif case in ("hidden Pi", "wrong hidden Pi"):
        domains.pop()
        arg = e.nat if case == "wrong hidden Pi" else e.var(n)
        ty = e.let(e.nat, e.zero, e.pi(arg, e.var(n + 1)))
    elif case == "extra lambda":
        lambdas.append(e.nat)
        value = e.var(0)
    for domain in reversed(domains):
        ty = e.pi(domain, ty)
    for domain in reversed(lambdas):
        value = e.lam(domain, value)
    e.decl(name, ty, value, kind)
    e.rows[-2][kind]["levelParams"] = params


GOOD = ("same", "proof", "universe", "equivalent", "tail", "hidden Pi")
BAD = ("wrong result", "universe mismatch", "wrong theorem", "bad domain",
       "different", "bad tail", "wrong hidden Pi", "extra lambda")


def capture(e, n, phase, wrong):
    # The outer x and each inner y have the same type. Comparing
    # (fun y => x) with (fun y => y) must open a distinct local.
    nat, var = e.nat, e.var
    body = var(n)
    left = e.lam(nat, var(n + 1))
    right = e.lam(nat, var(0) if wrong else var(n + 1))
    if phase == "function":
        a, b, ty = left, right, e.pi(nat, nat)
    elif phase == "application":
        a, b, ty = e.app(left, var(0)), e.app(right, var(0)), nat
    else:
        a, b, ty = body, var(0) if wrong else body, nat
    statement, proof = e.eq(ty, a, b), e.refl(ty, a)
    for i in reversed(range(n + 1)):
        statement, proof = e.pi(nat, statement), e.lam(nat, proof)
        if phase == "partial" and i == 1:
            # The type and value share just the outer binder before the let.
            proof = e.let(statement, proof, var(0))
    e.decl("probe", statement, proof, "thm")


class Binders(unittest.TestCase):
    def test_capture(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "scope.ndjson"
            for version in ("37", "38"):
                base, checker = toolchain(version)
                for n in (1, 65):
                    for phase in ("partial", "function", "application"):
                        for wrong in (False, True):
                            with self.subTest(version=version, n=n, phase=phase, wrong=wrong):
                                e = Export(base)
                                capture(e, n, phase, wrong)
                                path.write_bytes(e.data())
                                lean, runs = check(path, checker)
                                if lean is not None:
                                    self.assertEqual(lean[0], int(wrong), lean)
                                ref = runs["reference", 1]
                                self.assertEqual(ref[0], int(wrong), ref)
                                if wrong:
                                    self.assertIn("blean: probe: ", ref[2])
                                for mode, result in runs.items():
                                    self.assertEqual(result, ref, mode)

    def test_telescope(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "binders.ndjson"
            for version in ("37", "38"):
                base, checker = toolchain(version)
                for n in (2, 65):
                    for case in GOOD + BAD:
                        with self.subTest(version=version, binders=n, case=case):
                            e = Export(base)
                            # A long identical prefix, a shorter one with a
                            # different sort, then a return to the original.
                            telescope(e, "before", n, "same")
                            telescope(e, "middle", 1, "proof")
                            telescope(e, "again", n, "same")
                            telescope(e, "probe", n, case)
                            path.write_bytes(e.data())
                            lean, runs = check(path, checker)
                            expected = int(case in BAD)
                            if lean is not None:
                                self.assertEqual(lean[0], expected, lean)
                                if expected:
                                    self.assertIn("while replaying declaration 'probe'", lean[1] + lean[2])
                            ref = runs["reference", 1]
                            self.assertEqual(ref[0], expected, ref)
                            if expected:
                                self.assertIn("blean: probe: ", ref[2])
                            for mode, result in runs.items():
                                self.assertEqual(result, ref, mode)


if __name__ == "__main__":
    unittest.main()
