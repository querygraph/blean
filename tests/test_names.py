"""Constants that a kernel knows by name, defined otherwise by the file.

Lean drops outParam, semiOutParam, optParam and autoParam from the binder types of a
recursor that it makes, whatever the file says they are. If one means another proposition,
the recursor hands out proofs of what nobody has proved. BLean types every recursor.

Before format 3.2 a text literal stands for String.ofList of its characters. If the file
gives that name another type, BLean does not decide about literals.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).parent))
from test_sets import Export

ROOT = Path(__file__).resolve().parent.parent
BLEAN = os.environ.get("BLEAN", str(ROOT / "blean"))


def base(version):
    with open(ROOT / "tests/data" / f"init{version}.ndjson", encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def name(e, text, parent=0):
    i = e.next_name
    e.next_name += 1
    e.ids[text if not parent else f"{parent}.{text}"] = i
    e.rows.append({"in": i, "str": dict(pre=e.ids[parent] if parent else 0, str=text)})
    return i


def marked(version, marker, strip):
    """False from a field `marker false`, where marker makes every proposition true."""
    e = Export(base(version))
    prop = e.expr(sort=0)
    false = e.pi(prop, e.var(0))
    true = e.pi(prop, e.pi(e.var(0), e.var(1)))
    proof = e.lam(prop, e.lam(e.var(0), e.var(0)))
    two = marker in ("optParam", "autoParam")
    ty, val = e.pi(prop, prop), e.lam(prop, true)
    args = [false]
    if two:
        ty, val, args = e.pi(prop, ty), e.lam(prop, val), [false, true]
    field = e.app(e.decl(marker, ty, val, "def"), *args)
    seen = false if strip else field
    u = e.ids.get("u") or name(e, "u")
    level = next((r["il"] for r in e.rows if r.get("param") == u), None)
    if level is None:
        level = max(r["il"] for r in e.rows if "il" in r) + 1
        e.rows.append(dict(il=level, param=u))
    x, mk, rec = name(e, "Box"), name(e, "mk", "Box"), name(e, "rec", "Box")
    box = e.const("Box")
    motive = e.pi(box, e.expr(sort=level))
    minor = e.pi(seen, e.app(e.var(1), e.app(e.const("Box.mk"), e.var(0))))
    rec_ty = e.pi(motive, e.pi(minor, e.pi(box, e.app(e.var(2), e.var(0)))))
    rhs = e.lam(motive, e.lam(minor, e.lam(seen, e.app(e.var(1), e.var(0)))))
    kind = dict(all=[x], ctors=[mk], isRec=False, isUnsafe=False, levelParams=[], name=x, numIndices=0,
                numNested=0, numParams=0, type=e.expr(sort=e.one))
    if version == "37":
        kind.update(isReflexive=False)
    else:
        kind.update(isImpredicative=False, isK=False, hasProjections=True, hasEta=True, hasLargeElim=True)
    e.rows.append(dict(inductive=dict(
        types=[kind],
        ctors=[dict(cidx=0, induct=x, isUnsafe=False, levelParams=[], name=mk, numFields=1, numParams=0,
                    type=e.pi(field, box))],
        recs=[dict(all=[x], isUnsafe=False, k=False, levelParams=[u], name=rec, numIndices=0, numMinors=1,
                   numMotives=1, numParams=0, rules=[dict(ctor=mk, nfields=1, rhs=rhs)], type=rec_ty)])))
    # The rows of the terms made above must come before the block.
    e.rows.append(e.rows.pop(next(i for i, r in enumerate(e.rows) if "inductive" in r and r["inductive"]["types"][0]["name"] == x)))
    if strip is not None:
        bad = e.app(e.const("Box.rec", 0), e.lam(box, false), e.lam(seen, e.var(0)), e.app(e.const("Box.mk"), proof))
        e.decl("bad", false, bad, "thm")
    return e


def verdict(e, **env):
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "case.ndjson"
        path.write_bytes(e.data())
        return [subprocess.run([BLEAN, "native", "-j", j, str(path)], capture_output=True, text=True,
                               env=dict(os.environ, **env)) for j in "18"]


class Names(unittest.TestCase):
    def test_markers(self):
        for version in ("37", "38"):
            for marker in ("outParam", "semiOutParam", "optParam", "autoParam", "someParam"):
                for strip in (False, True):
                    e = marked(version, marker, strip)
                    for env in ({}, {"BLEAN_REFERENCE": "1"}):
                        with self.subTest(version=version, marker=marker, strip=strip, **env):
                            for r in verdict(e, **env):
                                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
