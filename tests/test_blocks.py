r"""Inductive blocks with something wrong in one place, next to right ones.

`data/Blocks.lean` declares small inductive types with a marker in them, and
Lean wrote `data/blocks37.ndjson` and `data/blocks38.ndjson` from it. A case
puts another term in place of the marker, in the types of the families, of the
constructors or of the recursors. All the rest stays as Lean wrote it, so that
nothing else in the file can be the reason for a rejection. Both kernels must
give the verdict below, which is Lean's. Each installed leanchecker is asked too.

    leanexport Blocks -- size marker Marker Plain Chain Nest Pair Keyed Wrapped \
        Given Fam Left Right Upper Lower Index Hold Under Deep Held At Small
"""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import tempfile
import unittest

from test_sets import check, toolchain

DATA = Path(__file__).resolve().parent / "data"
ALL = ("types", "ctors", "recs")
CHILDREN = {"app": ("fn", "arg"), "lam": ("type", "body"), "forallE": ("type", "body"),
            "letE": ("type", "value", "body"), "proj": ("struct",)}


class Block:
    """The rows up to the block of `family`, which can still be changed."""

    def __init__(self, rows, family):
        self.names, self.rows, self.exprs, self.ids, self.levels = {0: ""}, [], {}, {}, {}
        for row in rows:
            if "in" in row:
                part = row.get("str") or row["num"]
                pre = self.names[part["pre"]]
                self.names[row["in"]] = (pre + "." if pre else "") + str(part.get("str", part.get("i")))
            elif "ie" in row:
                body = {k: v for k, v in row.items() if k != "ie"}
                self.exprs[row["ie"]] = body
                self.ids[json.dumps(body, sort_keys=True)] = row["ie"]
            elif "il" in row:
                self.levels[json.dumps({k: v for k, v in row.items() if k != "il"})] = row["il"]
            elif "inductive" in row:
                self.block = json.loads(json.dumps(row["inductive"]))
                if family in [self.names[t["name"]] for t in self.block["types"]]:
                    break
            self.rows.append(dict(row))
        self.name = {v: k for k, v in self.names.items()}

    def add(self, **body):
        key = json.dumps(body, sort_keys=True)
        if key not in self.ids:
            self.ids[key] = len(self.exprs)
            self.exprs[len(self.exprs)] = body
            self.rows.append(dict(body, ie=self.ids[key]))
        return self.ids[key]

    def level(self, **body):
        key = json.dumps(body)
        if key not in self.levels:
            self.levels[key] = len(self.levels) + 1
            self.rows.append(dict(body, il=self.levels[key]))
        return self.levels[key]

    def const(self, name, *levels):
        return self.add(const=dict(name=self.name[name], us=list(levels)))

    def app(self, fn, *args):
        for arg in args:
            fn = self.add(app=dict(fn=fn, arg=arg))
        return fn

    def lam(self, ty, body):
        return self.add(lam=dict(type=ty, body=body, binderInfo="default", name=0))

    def pi(self, ty, body):
        return self.add(forallE=dict(type=ty, body=body, binderInfo="default", name=0))

    def var(self, i):
        return self.add(bvar=i)

    def ignore(self, ty, value):
        """Zero, for anyone who does not look at `value`."""
        return self.app(self.lam(ty, self.const("Nat.zero")), value)

    def swap(self, root, old, new):
        """`root` with the closed term `old` replaced by `new`, whose variables
        are those in scope where `old` stands."""
        done = {old: new}

        def go(e):
            if e not in done:
                (kind, body), = self.exprs[e].items()
                parts = {k: go(body[k]) for k in CHILDREN.get(kind, ())}
                done[e] = self.add(**{kind: dict(body, **parts)}) if any(parts[k] != body[k] for k in parts) else e
            return done[e]
        return go(root)

    def put(self, marker, new, parts, only=None):
        old = self.const(marker)
        for part in parts:
            for d in self.block[part]:
                if only is None or self.names[d["name"]] == only:
                    d["type"] = self.swap(d["type"], old, new)
                    for rule in d.get("rules", ()):
                        rule["rhs"] = self.swap(rule["rhs"], old, new)

    def rename(self, old, new):
        for row in self.rows:
            if old in self.name and row.get("in") == self.name[old]:
                row["str"] = dict(row["str"], str=new)

    def data(self):
        rows = [*self.rows, {"inductive": self.block}]
        return "".join(json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n" for row in rows).encode()


# --- Terms for a marker of type Nat, in the type of a constructor's last field ---

def zero(b): return b.const("Nat.zero")
def last(b): return b.var(0)
def before(b): return b.var(1)
def ill_typed(b): return b.app(b.const("Nat.succ"), b.const("Nat"))
def hidden(b): return b.ignore(b.const("Nat"), b.const("Nat"))


def undeclared(b):
    # The parameter `u` belongs to the recursors only.
    s = b.add(sort=b.level(param=b.name["u"]))
    return b.ignore(b.pi(s, s), b.lam(s, b.var(0)))


def value(family): return lambda b: b.ignore(b.const(family), b.var(0))
def made(family, maker): return lambda b: b.ignore(b.const(family), b.app(b.const(maker), zero(b)))
def field(family): return lambda b: b.add(proj=dict(typeName=b.name[family], idx=0, struct=b.var(0)))
def length(b): return b.app(b.const("size"), b.const("Nest"), b.var(0))
def a_list(b): return b.ignore(b.app(b.const("List", 0), b.const("Nest")), b.var(0))


def same(family):
    """Well typed only if the last two fields `t` and `u` are equal: the
    function `fun (F : family -> Type) (y : F u) => (fun (_ : F t) => 0) y`."""
    def term(b):
        t, zero_ = b.const(family), b.const("Nat.zero")
        dom = b.pi(t, b.add(sort=b.level(succ=0)))
        inner = b.app(b.lam(b.app(b.var(1), b.var(3)), zero_), b.var(0))
        ty = b.pi(dom, b.pi(b.app(b.var(0), b.var(1)), b.const("Nat")))
        return b.ignore(ty, b.lam(dom, b.lam(b.app(b.var(0), b.var(1)), inner)))
    return term


def other_wrapper(b):
    # Lean leaves out `optParam` by its name, whatever that is here.
    wrapped = b.app(b.const("changed", b.level(succ=0)), b.const("Nat"), b.const("marker"))
    for rec in b.block["recs"]:
        rec["type"] = b.swap(rec["type"], wrapped, b.const("Nat"))
        for rule in rec["rules"]:
            rule["rhs"] = b.swap(rule["rhs"], wrapped, b.const("Nat"))
    b.rename("optParam", "replaced")
    b.rename("changed", "optParam")
    return zero(b)


# --- Terms for a marker of type Type ---

def named(name): return lambda b: b.const(name)
def sort(level): return lambda b: b.add(sort=b.level(succ=0) if level else 0)
def indexed(b): return b.app(b.const("At"), b.const("Nat"))


def inside(family):
    """The family itself. The type is a recursive one then, whatever else is wrong."""
    def term(b):
        for ty in b.block["types"]:
            ty["isRec"] = True
        return b.const(family)
    return term


# --- Other mistakes in a constructor ---

def wrong_result(b):
    maker, = [c for c in b.block["ctors"] if b.names[c["name"]] == "Left.two"]
    maker["type"] = b.const("Right")
    return zero(b)


def another_field(b):
    b.block["ctors"][0]["numFields"] += 1
    return zero(b)


# Family, marker, what to put there, where, and whether Lean accepts.
CASES = {
    "earlier-field": ("Plain", "marker", last, ALL, True),
    "closed": ("Plain", "marker", zero, ALL, True),
    "ill-typed-field": ("Plain", "marker", ill_typed, ALL, False),
    "hidden-in-field": ("Plain", "marker", hidden, ALL, False),
    "undeclared-level": ("Plain", "marker", undeclared, ALL, False),
    "other-recursor": ("Plain", "marker", zero, ("recs",), False),
    "field-before": ("Chain", "marker", before, ALL, True),
    "own-value": ("Chain", "marker", value("Chain"), ALL, True),
    "own-projection": ("Chain", "marker", field("Chain"), ALL, False),
    "nested-value": ("Nest", "marker", a_list, ALL, True),
    "nested-length": ("Nest", "marker", length, ALL, False),
    "own-constructor": ("Pair", "marker", made("Pair", "Pair.one"), ALL, False),
    "ill-typed-key": ("Keyed", "marker", hidden, ALL, False),
    "constructor-in-key": ("Keyed", "marker", made("Keyed", "Keyed.leaf"), ALL, False),
    "key": ("Keyed", "marker", zero, ALL, True),
    "other-constructor": ("Upper", "marker", made("Lower", "Lower.mk"), ALL, False),
    "other-projection": ("Upper", "marker", field("Lower"), ALL, False),
    "other-value": ("Upper", "marker", value("Lower"), ALL, True),
    "one-value": ("Left", "marker", same("Right"), ALL, False),
    "default": ("Given", "marker", zero, ALL, True),
    "ill-typed-default": ("Given", "marker", hidden, ALL, False),
    "wrapper": ("Wrapped", "marker", zero, ALL, True),
    "ill-typed-recursor": ("Wrapped", "marker", other_wrapper, ALL, False),
    "family": ("Fam", "Marker", named("Nat"), ("types",), True),
    "ill-typed-family": ("Fam", "Marker", zero, ("types",), False),
    "family-in-itself": ("Fam", "Marker", named("Fam"), ("types",), False),
    "family-after": ("Left", "Marker", named("Right"), ("types",), False),
    "family-before": ("Right", "Marker", named("Left"), ("types",), False),
    "parameter": ("Index", "marker", zero, ALL, True),
    "ill-typed-parameter": ("Index", "marker", hidden, ALL, False),
    "nothing-negative": ("Under", "Marker", named("Nat"), ALL, True),
    "negative": ("Under", "Marker", inside("Under"), ALL, False),
    "negative-twice": ("Deep", "Marker", inside("Deep"), ALL, False),
    "nothing-held": ("Held", "Marker", named("Nat"), ALL, True),
    "held": ("Held", "Marker", inside("Held"), ALL, False),
    "index": ("At", "Marker", named("Nat"), ALL, True),
    "family-in-index": ("At", "Marker", indexed, ALL, False),
    "small-field": ("Small", "Marker", sort(0), ALL, True),
    "large-field": ("Small", "Marker", sort(1), ALL, False),
    "right-result": ("Left", "marker", zero, ALL, True),
    "wrong-result": ("Left", "marker", wrong_result, ALL, False),
    "wrong-number-of-fields": ("Plain", "marker", another_field, ALL, False),
}


# Lean 4.37 checks the parameters of a nested occurrence only when the
# constructors are there, so one may occur in its own type. We never allow it.
LEAN_437_ACCEPTS = {"constructor-in-key"}


def make(rows, case):
    family, marker, term, parts, _ = CASES[case]
    b = Block(rows, family)
    b.put(marker, term(b), parts, family if parts == ("types",) else None)
    return b.data()


class Blocks(unittest.TestCase):
    def compare(self, version):
        rows = [json.loads(row) for row in (DATA / f"blocks{version}.ndjson").read_text().splitlines()]
        _, checker = toolchain(version)
        with tempfile.TemporaryDirectory() as folder:
            paths = {case: Path(folder) / f"{case}.ndjson" for case in CASES}
            for case, path in paths.items():
                path.write_bytes(make(rows, case))
            with ThreadPoolExecutor(max_workers=3) as pool:
                for case, (lean, results) in zip(paths, pool.map(lambda path: check(path, checker), paths.values())):
                    with self.subTest(version=version, case=case):
                        expected = int(not CASES[case][-1])
                        if lean is not None:
                            odd = version == "37" and case in LEAN_437_ACCEPTS
                            self.assertEqual(lean[0], 0 if odd else expected, lean)
                        for kernel, (status, out, err) in results.items():
                            self.assertEqual(status, expected, (kernel, out, err))

    def test_lean_437(self):
        self.compare("37")

    def test_lean_438(self):
        self.compare("38")


if __name__ == "__main__":
    unittest.main()
