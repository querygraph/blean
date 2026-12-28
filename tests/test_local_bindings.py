"""A local binding in the field of an inductive type and in its recursor.

Astra (Codex). The distinction was exposed by lojok's field_let_nondep.
This builds a new family in each of the two small exports of test_sets.
"""
from pathlib import Path
import itertools
import tempfile
import unittest

from test_sets import Export, check, toolchain


def recursor(e, field, minor, rule):
    # Parcel.mk : FamilyOf (let x := 0; x) -> Parcel.
    # The constructor, minor premise and equation must agree on nondep.
    def name(part, parent=0):
        i = e.next_name
        e.next_name += 1
        e.rows.append({"in": i, "str": dict(pre=parent, str=part)})
        return i

    t = name("Parcel")
    mk, rec, u = name("mk", t), name("rec", t), e.ids.get("u") or name("u")
    level = next((r["il"] for r in e.rows if r.get("param") == u), None)
    if level is None:
        level = max(r["il"] for r in e.rows if "il" in r) + 1
        e.rows.append(dict(il=level, param=u))
    sort = e.expr(sort=e.one)
    predicate = e.decl("FamilyOf", e.pi(e.nat, sort))
    family = e.expr(const=dict(name=t, us=[]))
    ctor = e.expr(const=dict(name=mk, us=[]))
    x, f, motive = e.var(0), e.var(1), e.var(2)

    def local(have):
        term = e.expr(letE=dict(type=e.nat, value=e.zero, body=x, name=0, nondep=have))
        return e.app(predicate, term)

    def branch(have):
        return e.pi(local(have), e.app(f, e.app(ctor, x)))

    target = e.pi(family, e.expr(sort=level))
    ty = e.pi(target, e.pi(branch(minor), e.pi(family, e.app(motive, x))))
    rhs = e.lam(target, e.lam(branch(rule), e.lam(local(rule), e.app(f, x))))
    info = dict(name=t, type=sort, all=[t], ctors=[mk], isRec=False, isUnsafe=False,
                numIndices=0, numNested=0, numParams=0, levelParams=[])
    if e.legacy:
        info.update(isReflexive=False)
    else:
        info.update(hasEta=False, hasLargeElim=True, hasProjections=False,
                    isImpredicative=False, isK=False)
    construct = dict(name=mk, type=e.pi(local(field), family), cidx=0, induct=t,
                     isUnsafe=False, levelParams=[], numFields=1, numParams=0)
    elim = dict(name=rec, type=ty, all=[t], isUnsafe=False, k=False, levelParams=[u],
                numIndices=0, numMinors=1, numMotives=1, numParams=0,
                rules=[dict(ctor=mk, nfields=1, rhs=rhs)])
    e.rows.append(dict(inductive=dict(ctors=[construct], recs=[elim], types=[info])))
    return e.data()


class LocalBindings(unittest.TestCase):
    def test_recursor(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "parcel.ndjson"
            for version in ("37", "38"):
                base, checker = toolchain(version)
                for bits in itertools.product((False, True), repeat=3):
                    with self.subTest(version=version, flags=bits):
                        path.write_bytes(recursor(Export(base), *bits))
                        expected = int(len(set(bits)) != 1)
                        lean, results = check(path, checker)
                        if lean is not None:
                            self.assertEqual(lean[0], expected, lean)
                        for mode, r in results.items():
                            self.assertEqual(r[0], expected, (mode, r))


if __name__ == "__main__":
    unittest.main()
