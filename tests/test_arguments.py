"""An argument is checked whatever its form, and wherever a wrong part of it stands.

The fast kernel builds most arguments at once and checks their values. A projection is
built with what it is taken from. A `let`, a function applied to arguments and a large
term wait until their value is asked for. The wrong terms here have the wanted type at
first sight, or drop their wrong part when they reduce.
"""
from pathlib import Path
import tempfile
import unittest

from test_sets import Export, check, toolchain


def cases(e):
    nat, zero, succ = e.nat, e.zero, e.const("Nat.succ")
    arrow = e.pi(nat, nat)

    def pairs(a, b):
        return e.app(e.const("Prod", 0, 0), a, b)

    def make(a, b, x, y):
        return e.app(e.const("Prod.mk", 0, 0), a, b, x, y)

    def field(i, x, family="Prod"):
        return e.expr(proj=dict(typeName=e.ids[family], idx=i, struct=x))

    def nested(levels, x):
        """((((x, 0).1, 0).1, 0).1 …"""
        for _ in range(levels):
            x = field(0, make(nat, nat, x, zero))
        return x

    point, both = e.decl("point", pairs(nat, nat)), e.decl("both", pairs(arrow, nat))
    twice = pairs(pairs(nat, nat), nat)
    x = e.var(0)
    first = e.lam(nat, zero)
    # use p : P p.1 → Nat, whatever p is.
    family = e.decl("P", e.pi(nat, e.expr(sort=e.one)))
    use = e.decl("use", e.pi(pairs(nat, nat), e.pi(e.app(family, field(0, x)), nat)))
    other = e.decl("other", pairs(nat, nat))
    same, second, foreign = (e.decl(name, e.app(family, t)) for name, t in (
        ("same", field(0, point)), ("second", field(1, point)), ("foreign", field(0, other))))
    right = {
        "field of a constant": field(1, point),
        "field of a pair": field(0, make(nat, nat, zero, zero)),
        "field of a field": field(1, field(0, make(pairs(nat, nat), nat, point, zero))),
        "field of a variable": e.app(e.lam(pairs(nat, nat), e.app(succ, field(0, x))), point),
        "field of a field of a variable": e.app(e.lam(twice, e.app(succ, field(0, field(0, x)))), make(pairs(nat, nat), nat, point, zero)),
        "field that is applied": e.app(field(0, both), zero),
        "field of a let": field(0, e.let(nat, zero, make(nat, nat, x, x))),
        "type that reads the field": e.app(use, point, same),
        "let": e.let(nat, zero, x),
        "let that is applied": e.app(e.let(nat, zero, e.lam(nat, e.var(1))), zero),
        "function that is applied": e.app(e.lam(nat, x), zero),
        "small": nested(300, zero),
        "large": nested(1500, zero),
    }
    wrong = {
        "wrong part of a pair": field(0, make(nat, nat, zero, nat)),
        "wrong part further in": field(0, make(nat, nat, zero, e.app(succ, nat))),
        "wrong part of a pair in a pair": field(0, field(0, make(pairs(nat, nat), nat, make(nat, nat, zero, nat), zero))),
        "wrong part beside a variable": e.app(e.lam(nat, e.app(succ, field(0, make(nat, nat, x, nat)))), zero),
        "field of no pair": field(0, zero),
        "field of another structure": field(0, point, "PLift"),
        "field that is missing": field(2, point),
        "field of another type": field(0, both),
        "field applied to a wrong argument": e.app(field(0, both), nat),
        "field that is no function": e.app(field(1, both), zero),
        "type that reads another field": e.app(use, point, second),
        "type that reads the field of another pair": e.app(use, point, foreign),
        "wrong value of a let": e.let(nat, nat, zero),
        "wrong type of a let": e.let(zero, zero, zero),
        "wrong let that is applied": e.app(e.let(nat, nat, first), zero),
        "wrong argument that is dropped": e.app(first, nat),
        "small": nested(300, nat),
        "large": nested(1500, nat),
    }
    return right, wrong


class Arguments(unittest.TestCase):
    def compare(self, version):
        base, checker = toolchain(version)

        def add(e, name, t, depth):
            for _ in range(depth):
                t = e.app(e.const("Nat.succ"), t)
            e.decl(name, e.nat, t, "def")

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / f"arguments{version}.ndjson"
            e = Export(base)
            for i, t in enumerate(cases(e)[0].values()):
                for depth in (1, 2):
                    add(e, f"probe{i}-{depth}", t, depth)
            path.write_bytes(e.data())
            lean, runs = check(path, checker)
            if lean is not None:
                self.assertEqual(lean[0], 0, lean)
            for mode, (status, _, err) in runs.items():
                self.assertEqual(status, 0, (mode, err))
            for name in cases(Export(base))[1]:
                for depth in (1, 2):
                    e = Export(base)
                    add(e, "probe", cases(e)[1][name], depth)
                    path.write_bytes(e.data())
                    with self.subTest(version=version, case=name, depth=depth):
                        lean, runs = check(path, checker)
                        if lean is not None:
                            self.assertEqual(lean[0], 1, lean)
                            self.assertIn("while replaying declaration 'probe'", lean[1] + lean[2])
                        for mode, (status, _, err) in runs.items():
                            self.assertEqual(status, 1, (mode, err))
                            self.assertIn("blean: probe: ", err, mode)

    def test_lean_437(self):
        self.compare("37")

    def test_lean_438(self):
        self.compare("38")


if __name__ == "__main__":
    unittest.main()
