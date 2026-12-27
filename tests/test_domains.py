"""A binder's domain is a term too, and must be checked when it is an application.

The fast kernel evaluates such a domain and checks its value. Each wrong domain
here has a type that looks right, or a value that is the wanted type, so only a
check of the application itself notices.
"""
from pathlib import Path
import tempfile
import unittest

from test_sets import Export, check, toolchain


def two(e):
    """The universe level 2."""
    for r in e.rows:
        if r.get("succ") == e.one:
            return r["il"]
    new = 1 + max(r["il"] for r in e.rows if "il" in r)
    e.rows.append({"il": new, "succ": e.one})
    return new


def cases(e):
    nat, zero, succ = e.nat, e.zero, e.const("Nat.succ")
    small, large = e.expr(sort=e.one), e.expr(sort=two(e))
    # pick n = Nat and types n = Type, whatever n is.
    pick = e.decl("pick", e.pi(nat, small), e.lam(nat, nat), "def")
    types = e.decl("types", e.pi(nat, large), e.lam(nat, small), "def")

    def function(*domains):
        """The function that takes these and returns 0, with its type."""
        ty, value = nat, zero
        for d in reversed(domains):
            ty, value = e.pi(d, ty), e.lam(d, value)
        return ty, value

    x = e.var(0)
    return {
        "equation": (0, *function(e.eq(nat, zero, zero))),
        "open equation": (0, *function(nat, e.eq(nat, x, zero))),
        "value is the type": (0, e.pi(nat, nat), e.lam(e.app(pick, zero), x)),
        "universe": (0, large, e.pi(e.app(types, zero), nat)),
        "wrong argument": (1, *function(e.eq(nat, zero, nat))),
        "wrong argument beside a variable": (1, *function(nat, e.eq(nat, x, nat))),
        "wrong argument further in": (1, *function(e.eq(nat, e.app(succ, nat), zero))),
        "wrong argument that is dropped": (1, e.pi(nat, nat), e.lam(e.app(pick, nat), x)),
        "wrong argument that is dropped, in the type": (1, e.pi(e.app(pick, nat), nat), e.lam(nat, x)),
        "no type": (1, *function(e.app(succ, zero))),
        "no type beside a variable": (1, *function(nat, e.app(succ, x))),
        "universe too small": (1, small, e.pi(e.app(types, zero), nat)),
    }


class Domains(unittest.TestCase):
    def compare(self, version):
        base, checker = toolchain(version)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / f"domains{version}.ndjson"
            for name in cases(Export(base)):
                e = Export(base)
                wrong, ty, value = cases(e)[name]
                e.decl("probe", ty, value, "def")
                path.write_bytes(e.data())
                with self.subTest(version=version, case=name):
                    lean, runs = check(path, checker)
                    if lean is not None:
                        self.assertEqual(lean[0], wrong, lean)
                        if wrong:
                            self.assertIn("while replaying declaration 'probe'", lean[1] + lean[2])
                    for mode, (status, _, err) in runs.items():
                        self.assertEqual(status, wrong, (mode, err))
                        if wrong:
                            self.assertIn("blean: probe: ", err, mode)

    def test_lean_437(self):
        self.compare("37")

    def test_lean_438(self):
        self.compare("38")


if __name__ == "__main__":
    unittest.main()
