"""Declaration boundaries and definitional equality. Written by Astra (Codex).

Two checked-in exports supply the primitives. With each matching toolchain:

    leanexport Init -- Eq Acc Nat Unit Prod And Prod.fst Prod.casesOn Quot.lift Nat.add PLift

Build all test terms directly, with shared IDs, so elaboration cannot change
the comparison. BLEAN defaults to ./blean. Each installed leanchecker adds
an independent replay. Set LEAN_437 or LEAN_438 to its toolchain root if
outside elan. The suite needs no compiler, network access or Lean install.
"""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


class Export:
    def __init__(self, base):
        self.rows = list(base)
        self.legacy = base[0]["meta"]["format"]["version"] == "3.1.0"
        names = {0: ""}
        self.exprs = {}
        for r in base:
            if "in" in r:
                part = r.get("str") or r["num"]
                pre = names[part["pre"]]
                names[r["in"]] = (pre + "." if pre else "") + str(part.get("str", part.get("i")))
            if "ie" in r:
                self.exprs[self.key({k: v for k, v in r.items() if k != "ie"})] = r["ie"]
            if r.get("succ") == 0:
                self.one = r["il"]
        self.ids = {v: k for k, v in names.items()}
        self.next_name = max(names) + 1
        self.next_expr = max(self.exprs.values()) + 1
        self.nat, self.zero = self.const("Nat"), self.const("Nat.zero")

    @staticmethod
    def key(row):
        return json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

    def data(self):
        return "".join(self.key(row) + "\n" for row in self.rows).encode()

    def expr(self, **row):
        key = self.key(row)
        if key not in self.exprs:
            i = self.next_expr
            self.next_expr += 1
            self.exprs[key] = i
            self.rows.append(dict(row, ie=i))
        return self.exprs[key]

    def const(self, name, *levels):
        return self.expr(const=dict(name=self.ids[name], us=list(levels)))

    def app(self, fn, *args):
        for arg in args:
            fn = self.expr(app=dict(fn=fn, arg=arg))
        return fn

    def pi(self, ty, body):
        return self.expr(forallE=dict(type=ty, body=body, binderInfo="default", name=0))

    def lam(self, ty, body):
        return self.expr(lam=dict(type=ty, body=body, binderInfo="default", name=0))

    def let(self, ty, val, body):
        return self.expr(letE=dict(type=ty, value=val, body=body, name=0, nondep=False))

    def var(self, i):
        return self.expr(bvar=i)

    def decl(self, name, ty, val=None, kind="axiom", *, abbrev=False):
        assert name not in self.ids
        i = self.next_name
        self.next_name += 1
        self.ids[name] = i
        self.rows.append({"in": i, "str": dict(pre=0, str=name)})
        d = dict(name=i, type=ty, levelParams=[])
        if kind == "axiom":
            d.update(isUnsafe=False)
        else:
            d.update(all=[i], value=val)
            if kind == "def":
                d.update(hints="abbrev" if abbrev else dict(regular=1), safety="safe")
        self.rows.append({kind: d})
        return self.const(name)

    def eq(self, ty, a, b, level=None):
        return self.app(self.const("Eq", self.one if level is None else level), ty, a, b)

    def refl(self, ty, a, level=None):
        return self.app(self.const("Eq.refl", self.one if level is None else level), ty, a)


def eta(e, rule):
    """Compare a partial recursor with an eta expansion and a neutral function."""
    n, z, u = e.nat, e.zero, e.one
    if rule == "pair":
        dom = e.app(e.const("Prod", 0, 0), n, n)
    elif rule == "unit":
        dom = e.const("PUnit", u)
    else:
        dom = e.eq(n, z, z)
    ty = e.pi(dom, n)
    f = e.decl("fn", ty)
    b = e.lam(dom, e.app(f, e.var(0)))
    if rule == "pair":
        # The minor rebuilds its pair. Its fields become projections.
        pair = e.app(e.const("Prod.mk", 0, 0), n, n, e.var(1), e.var(0))
        minor = e.lam(n, e.lam(n, e.app(f, pair)))
        a = e.app(e.const("Prod.rec", u, 0, 0), n, n, e.lam(dom, n), minor)
    elif rule == "unit":
        minor = e.app(f, e.const("PUnit.unit", u))
        a = e.app(e.const("PUnit.rec", u, u), e.lam(dom, n), minor)
    else:
        # Applying the partial recursor to h enables K. The minor uses
        # rfl while the expansion uses h, so we need proof irrelevance.
        motive = e.lam(n, e.lam(e.eq(n, z, e.var(0)), n))
        minor = e.app(f, e.refl(n, z))
        a = e.app(e.const("Eq.rec", u, u), n, z, motive, minor, z)
    if rule == "reverse":
        return ty, f, b, a
    if rule == "constant":
        return ty, a, e.lam(dom, minor), f
    if rule == "positive":
        return ty, a, b, e.lam(dom, minor)
    if rule == "lift":
        wrap = e.decl("wrap", e.pi(ty, n))
        return n, e.app(wrap, a), e.app(wrap, b), e.app(wrap, f)
    return ty, a, b, f


def acc_terms(e, x):
    """Compare recursion on a neutral proof, a constructor proof and the minor."""
    n, z, u = e.nat, e.zero, e.one
    rel = e.decl("rel", e.pi(n, e.pi(n, e.expr(sort=0))))
    family = e.app(e.const("Acc", u), n, rel)
    dom = e.app(family, x)
    h = e.decl("witness", dom)

    def step(t):
        return e.pi(n, e.pi(e.app(rel, e.var(0), t), e.app(family, e.var(1))))

    sub = e.decl("sub", step(x))
    intro = e.app(e.const("Acc.intro", u), n, rel, x, sub)
    # Lean 4.38 restricts Acc.rec to a Prop motive. Compare proofs there.
    legacy = e.legacy
    out = n if legacy else e.eq(n, z, z)
    c = x if legacy else e.refl(n, z)
    rec = e.const("Acc.rec", u, u) if legacy else e.const("Acc.rec", u)
    motive = e.lam(n, e.lam(e.app(family, e.var(0)), out))
    ih = e.pi(n, e.pi(e.app(rel, e.var(0), e.var(2)), out))
    minor = e.lam(n, e.lam(step(e.var(1)), e.lam(ih, e.var(2) if legacy else c)))
    go = e.app(rec, n, rel, motive, minor, x)
    return dom, h, intro, go, out, c


def acc(e, rule):
    dom, h, intro, go, out, c = acc_terms(e, e.decl("point", e.nat))
    # A regular definition allows the arguments to be compared before unfolding.
    if rule == "accDef":
        go = e.decl("go", e.pi(dom, out), e.lam(dom, e.app(go, e.var(0))), "def")
    return out, e.app(go, h), e.app(go, intro), c


def projection(e, rule):
    n, z = e.nat, e.zero
    prod = e.app(e.const("Prod", 0, 0), n, n)
    mk = e.app(e.const("Prod.mk", 0, 0), n, n)

    def proj(term, i):
        return e.expr(proj=dict(typeName=e.ids["Prod"], idx=i, struct=term))

    if rule == "structure":
        a = e.decl("point", prod)
        b = e.app(mk, proj(a, 0), proj(a, 1))
        return prod, a, b, e.decl("aliasPair", prod, b, "def")
    one = e.app(e.const("Nat.succ"), z)
    a = proj(e.app(mk, one, z), 0)
    b = e.expr(natVal="1")
    c = e.decl("aliasNat", n, one, "def")
    return n, a, b, c


def on_proof(e, rule):
    """Compare a neutral proof, a constructor proof, and the expected reduct."""
    n, z, u = e.nat, e.zero, e.one
    p, r = e.eq(n, z, z), e.refl(n, z)
    if e.legacy:
        dom, h, intro, go, _, _ = acc_terms(e, z)
    else:
        # And.rec still returns data in 3.2. Eta expands the neutral proof.
        dom = e.app(e.const("And"), p, p)
        h = e.decl("unknownProof", dom)
        intro = e.app(e.const("And.intro"), p, p, r, r)
        go = e.app(e.const("And.rec", u), p, p, e.lam(dom, n), e.lam(p, e.lam(p, z)))

    def definition(name, ty, value):
        return e.decl(name, ty, value, "def", abbrev=rule.endswith("Abbrev"))

    if rule in ("elimDef", "elimAbbrev") or rule.startswith("proof"):
        go = definition("go", e.pi(dom, n), e.lam(dom, e.app(go, e.var(0))))
    if rule.startswith(("field", "apply", "rebuild")):
        extra = rule.startswith("apply")
        field = e.pi(n, n) if extra else n
        prod = e.app(e.const("Prod", 0, 0), field, n)
        mk = e.app(e.const("Prod.mk", 0, 0), field, n)
        val = e.lam(n, e.app(go, e.var(1))) if extra else e.app(go, e.var(0))
        instance = definition("instanceOf", e.pi(dom, prod), e.lam(dom, e.app(mk, val, z)))
        if rule.startswith("rebuild"):
            def proj(i):
                return e.expr(proj=dict(typeName=e.ids["Prod"], idx=i, struct=e.var(0)))
            coerce = e.decl("rebuild", e.pi(prod, prod), e.lam(prod, e.app(mk, proj(0), proj(1))),
                            "def", abbrev=True)

        def get(t):
            box = e.app(instance, t)
            if rule.startswith("rebuild"):
                box = e.app(coerce, box)
            v = e.app(e.const("Prod.fst", 0, 0), field, n, box)
            return e.app(v, z) if extra else v

        return n, get(h), get(intro), z
    if rule == "match":
        # Put each proof in a data field. The minor extracts that proof.
        lift = e.app(e.const("PLift", 0), dom)
        prod = e.app(e.const("Prod", 0, 0), lift, n)
        down = e.expr(proj=dict(typeName=e.ids["PLift"], idx=0, struct=e.var(1)))
        minor = e.lam(lift, e.lam(n, e.app(go, down)))
        cases = e.app(e.const("Prod.casesOn", u, 0, 0), lift, n, e.lam(prod, n))

        def match(t):
            val = e.app(e.const("PLift.up", 0), dom, t)
            pair = e.app(e.const("Prod.mk", 0, 0), lift, n, val, z)
            return e.app(cases, pair, minor)

        return n, match(h), match(intro), z
    if rule == "quot":
        rel = e.lam(dom, e.lam(dom, p))
        same = e.eq(n, e.app(go, e.var(2)), e.app(go, e.var(1)))
        # Force an explicit dependency on Quot. Lean 4.37 replays only
        # Quot itself and can otherwise reach the lift before the primitive.
        quot = e.app(e.const("Quot", 0), dom, rel)
        respect_ty = e.pi(dom, e.pi(dom, e.pi(p, same)))
        respect = e.decl("respect", e.let(e.expr(sort=0 if e.legacy else u), quot, respect_ty))
        lift = e.app(e.const("Quot.lift", 0, u), dom, rel, n, go, respect)
        mk = e.app(e.const("Quot.mk", 0), dom, rel)
        return n, e.app(lift, e.app(mk, h)), e.app(lift, e.app(mk, intro)), z
    if rule.startswith("proof"):
        # The two arguments both check at P B. Comparing their inferred types
        # asks whether P A = P C, a different question.
        a, b, c = e.app(go, h), e.app(go, intro), z
        if rule in ("proofTwo", "proofTwoFlip"):
            bb = e.eq(n, b, b)
            use = e.decl("use2", e.pi(bb, e.pi(bb, n)))

            def pair(x, y):
                if rule == "proofTwoFlip":
                    x, y = y, x
                return e.app(use, e.refl(n, x), e.refl(n, y))

            # B and A agree. A and C do not in 3.1. Either position matters.
            return n, pair(b, a), pair(b, b), pair(a, c)
        if rule == "proofEq":
            use = e.decl("use", e.pi(e.eq(n, b, b), n))
            return n, *(e.app(use, e.refl(n, v)) for v in (a, b, c))
        pred = e.decl("pred", e.pi(n, e.expr(sort=0)))
        use = e.decl("use", e.pi(e.app(pred, b), n))
        return n, *(e.app(use, e.decl(name, e.app(pred, v)))
                    for name, v in zip(("pA", "pB", "pC"), (a, b, c)))
    a, b = e.app(go, h), e.app(go, intro)
    if rule in ("addLeft", "addRight"):
        add = e.const("Nat.add")
        one = e.expr(natVal="1")

        def plus(t):
            return e.app(add, t, one) if rule == "addLeft" else e.app(add, one, t)

        return n, plus(a), plus(b), one
    return n, a, b, z


MORE = ("elimRec", "elimDef", "elimAbbrev", "fieldDef", "fieldAbbrev", "applyDef",
        "applyAbbrev", "rebuildDef", "rebuildAbbrev", "match", "quot", "addLeft",
        "addRight", "proofType", "proofEq", "proofTwo", "proofTwoFlip")


def unit_functions(e, mode):
    # x = eta x = eta y = y. Both versions accept each link for PUnit,
    # but only 4.38 accepts the endpoints. Use Nat as a negative control.
    n = e.nat
    ty = e.pi(n, n if mode == "bad" else e.const("PUnit", e.one))
    x, y = e.decl("axX", ty), e.decl("axY", ty)
    ex, ey = (e.lam(n, e.app(f, e.var(0))) for f in (x, y))
    links = ((x, ex), (ex, ey), (ey, y))
    value = e.refl(ty, x)
    if mode == "local":
        for a, b in reversed(links):
            value = e.let(e.eq(ty, a, b), e.refl(ty, a), value)
    if mode in ("chain", "chain-prefix"):
        prev = None
        for name, (a, b) in zip(("first", "second", "third"), links):
            proof = e.refl(ty, a)
            if prev is not None:
                proof = e.let(*prev, proof)
            claim = e.eq(ty, a, b)
            prev = claim, e.decl(name, claim, proof, "thm")
        value = e.let(*prev, value)
    if mode != "chain-prefix":
        e.decl("target", e.eq(ty, x, y), value, "thm")
    return e.data()


def native_sum(e, mode):
    n, a, b, z = on_proof(e, "elimDef")
    # Counting by Nat.rec takes longer than the 2,000-step native attempt.
    steps = e.expr(natVal="3000")
    step = e.lam(n, e.lam(n, e.app(e.const("Nat.succ"), e.var(0))))
    count = e.app(e.const("Nat.rec", e.one), e.lam(n, n), z, step, steps)
    x, y = (e.app(e.const("Nat.add"), v, count) for v in (a, b))
    if mode == "reverse":
        x, y = y, x
    if mode in ("count", "bad"):
        x, y = y, steps if mode == "count" else e.expr(natVal="3001")
    e.decl("target", e.eq(n, x, y), e.refl(n, x), "thm")
    return e.data()


# A local function has no constant's mask. Positions are zero-based.
PROOF_SLOTS = {"proofLocal": None, "proof59": 59, "proof60": 60}


def changed_proof(e, rule, mode):
    # Before reduction the proof has type A = A. After beta, zeta or delta
    # it is rfl B. Both fit the argument of use, but only B agrees with C.
    n, a, b, c = on_proof(e, "elimDef")
    aa, bb = e.eq(n, a, a), e.eq(n, b, b)
    ty = e.pi(bb, n)
    slot = PROOF_SLOTS.get(rule, 0)
    if slot is None:
        use = e.var(0)
    else:
        for _ in range(slot):
            ty = e.pi(n, ty)
        use = e.app(e.decl("use", ty), *([c] * slot))
    rb = e.refl(n, b)
    if rule == "proofBeta" or rule in PROOF_SLOTS:
        proof = e.app(e.lam(aa, e.var(0)), rb)
    elif rule == "proofLet":
        proof = e.let(aa, rb, e.var(0))
    else:
        proof = e.decl("proof", aa, rb, "def")
    x = e.app(use, proof)
    other = {"A": a, "B": b, "C": c}[mode.removesuffix("-reverse")]
    y = e.app(use, e.refl(n, other))
    if slot is None:
        n, x, y = e.pi(ty, n), e.lam(ty, x), e.lam(ty, y)
    if mode.endswith("-reverse"):
        x, y = y, x
    e.decl("target", e.eq(n, x, y), e.refl(n, x), "thm")
    return e.data()


def let_scope(e, rule, mode):
    # The argument and the check inside the let see the annotation.
    # A let around the entire application reduces before its arguments
    # are compared, so there the value decides instead.
    n, a, b, c = on_proof(e, "elimDef")
    use = e.decl("use", e.pi(e.eq(n, b, b), n))
    declared, value = (a, b) if mode == "A" else (b, a)
    ty, pf = e.eq(n, declared, declared), e.refl(n, value)
    x, y = e.app(use, e.var(0)), e.app(use, e.refl(n, c))
    if rule == "letInside":
        test = e.let(e.eq(n, x, y), e.refl(n, x), e.refl(n, c))
        e.decl("target", e.eq(n, c, c), e.let(ty, pf, test), "thm")
    else:
        if rule == "letOutside":
            x = e.let(ty, pf, x)
        else:
            x = e.app(use, e.let(ty, pf, e.var(0)))
        e.decl("target", e.eq(n, x, y), e.refl(n, x), "thm")
    return e.data()


def mask_probe(base, position, bad):
    # The first 60 bits are for proofs. The four above them are flags.
    # Only one argument is data. Warm the same head on a separate pair
    # of proofs before comparing the two terms in the conclusion.
    e = Export(base)
    prop = e.eq(e.nat, e.zero, e.zero)
    p, q, r, s = [e.decl("proof" + str(i), prop) for i in range(4)]
    other = e.decl("other", e.nat)
    ty = e.nat
    for i in reversed(range(65)):
        ty = e.pi(e.nat if i == position else prop, ty)
    head = e.decl("maskProbe", ty)

    def term(proof, number=e.zero):
        args = [proof] * 65
        args[position] = number
        return e.app(head, *args)

    warm = e.eq(e.nat, term(p), term(q))
    claim = e.eq(e.nat, term(r), term(s, other if bad else e.zero))
    value = e.let(warm, e.refl(e.nat, term(p)), e.refl(e.nat, term(r)))
    e.decl("target", claim, value, "thm")
    return e.data()


def make(base, rule, mode):
    if rule.startswith("mask-"):
        return mask_probe(base, int(rule.split("-")[1]), mode == "bad")
    e = Export(base)
    if rule == "unitFunctions":
        return unit_functions(e, mode)
    if rule == "nativeSum":
        return native_sum(e, mode)
    if rule in ("letArgument", "letInside", "letOutside"):
        return let_scope(e, rule, mode)
    if rule in ("proofBeta", "proofLet", "proofDef") or rule in PROOF_SLOTS:
        return changed_proof(e, rule, mode)
    if rule in MORE:
        t, a, b, c = on_proof(e, rule)
    elif rule.startswith("acc"):
        t, a, b, c = acc(e, rule)
    elif rule in ("structure", "literal"):
        t, a, b, c = projection(e, rule)
    else:
        t, a, b, c = eta(e, rule)
    level = 0 if rule.startswith("acc") and not e.legacy else e.one

    def eq(x, y):
        return e.eq(t, x, y, level)

    def refl(x):
        return e.refl(t, x, level)

    ab, bc, ac = eq(a, b), eq(b, c), eq(a, c)
    ra, rb = refl(a), refl(b)
    first, second, last = ra, rb, ra
    shape = mode.removesuffix("-prefix")
    if shape.startswith("gate") or shape in ("fresh", "args", "bridge"):
        foo = e.decl("foo", e.pi(ac, ac))
        shared = last = e.app(foo, ra)

        def warmed(end):
            # Check both links in this declaration, then use the exact
            # application from target. The three lets bind no free variables.
            return e.let(ab, ra, e.let(bc, rb, e.let(ac, shared, end)))

        if shape in ("gate1", "gate12", "fresh"):
            first = warmed(first)
        if shape in ("gate2", "gate12", "fresh"):
            second = warmed(second)
        if shape == "fresh":
            last = e.app(e.decl("other", e.pi(ac, ac)), ra)
        if shape in ("args", "bridge"):
            # rfl B compares B to A and B to C separately, so foo (rfl B)
            # can be legal even when foo (rfl A) is not.
            via_b = e.app(foo, rb)
            first = e.let(ac, via_b, first)
            second = e.let(ac, via_b, second)
            if shape == "bridge":
                last = via_b
    if shape == "bad":
        # Reject even in the newer format, where more recursors reduce.
        last = refl(e.decl("unrelated", t))
    if shape == "local":
        last = e.let(ab, ra, e.let(bc, rb, ra))
    if shape not in ("cold", "local"):
        def gap(i):
            if shape == "gap":
                for j in range(17):
                    e.decl(f"filler{i}x{j}", e.eq(e.nat, e.zero, e.zero), e.refl(e.nat, e.zero), "thm")

        # Lean replays a dependency graph. Force the same order as the export.
        prev = e.decl("first", ab, first, "thm")
        gap(1)
        prev = e.decl("second", bc, e.let(ab, prev, second), "thm")
        gap(2)
        last = e.let(bc, prev, last)
    if not mode.endswith("-prefix"):
        e.decl("target", ac, last, "thm")
    return e.data()


RULES = ("direct", "reverse", "constant", "lift", "pair", "unit", "accDef",
         "acc", "positive", "structure", "literal")
MODES = ("cold", "chain-prefix", "chain", "gap", "args", "bridge", "gate",
         "gate1", "gate2", "gate12", "gate12-prefix", "fresh", "local", "bad")
WORKERS = (1, 2, 8)
VERSIONS = {"37": ("4.37.0", "3.1.0"), "38": ("4.38.0-rc1", "3.2.0")}


def cases(version):
    for position in range(59, 65):
        for mode in ("good", "bad"):
            yield f"mask-{position}", mode
    for rule in RULES:
        for mode in MODES:
            # In 3.2 the Acc results are proofs, so another proof is not
            # an unrelated value. Keep the same cases for both formats.
            if mode == "bad" and rule.startswith("acc"):
                continue
            yield rule, mode
    for rule in MORE:
        for mode in ("cold", "chain-prefix", "chain", "bad"):
            yield rule, mode
    for mode in ("cold", "chain-prefix", "chain", "local", "bad"):
        yield "unitFunctions", mode
    for mode in ("forward", "reverse", "count", "bad"):
        yield "nativeSum", mode
    if version == "37":
        for rule in PROOF_SLOTS:
            for mode in ("A", "C", "C-reverse"):
                yield rule, mode
        # proofLet-C below already covers the other direction.
        yield "letArgument", "B"
        for rule in ("letInside", "letOutside"):
            for mode in ("A", "B"):
                yield rule, mode
        for rule in ("proofBeta", "proofLet", "proofDef"):
            for mode in ("A", "B", "C", "A-reverse", "C-reverse"):
                yield rule, mode


def rejection(version, rule, mode):
    """Pin the official verdict and first failing theorem, including prefix tests."""
    if rule in ("letArgument", "letInside", "letOutside"):
        return "target" if mode == ("B" if rule == "letOutside" else "A") else None
    if rule in ("proofBeta", "proofLet", "proofDef") or rule in PROOF_SLOTS:
        return "target" if mode.removesuffix("-reverse") == "C" else None
    if rule == "nativeSum":
        if mode in ("count", "bad"):
            return "target" if mode == "bad" else None
        return "target" if version == "37" else None
    if rule.startswith("mask-"):
        return "target" if mode == "bad" else None
    if rule in MORE and version == "37" and mode != "cold":
        if rule == "match":
            return "second"
        if rule not in ("elimDef", "fieldDef", "rebuildDef") and not rule.startswith("proof"):
            return "first"
    if mode == "bad":
        return "target"
    if version == "38" or rule in ("positive", "structure", "literal"):
        return None
    if rule == "acc" and mode not in ("local", "cold"):
        return "first"
    if mode in ("chain-prefix", "bridge"):
        return None
    if mode in ("gate1", "gate12", "gate12-prefix", "fresh"):
        return "first"
    if mode == "gate2":
        return "second"
    return "target"


BASE_SHA256 = {
    "37": "e265b31bed1c042d46cdc8e874aea3c5c7939be0056415b38bfd53cafbc1d0c6",
    "38": "5d1737c40c08baebc13a4ccc908d9722dd1f7ab18b637b6a36ee92138d455f1b",
}


def toolchain(version):
    lean, fmt = VERSIONS[version]
    path = Path(__file__).resolve().parent / "data" / f"init{version}.ndjson"
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != BASE_SHA256[version]:
        raise ValueError(f"Base export has changed: {path}")
    base = [json.loads(row) for row in data.splitlines()]
    meta = base[0]["meta"]
    if (meta["lean"]["version"], meta["format"]["version"]) != (lean, fmt):
        raise ValueError(f"Wrong export for Lean {lean}: {meta}")
    key = "LEAN_4" + version
    elan = Path(os.environ.get("ELAN_HOME", Path.home() / ".elan"))
    default = elan / "toolchains" / ("leanprover--lean4---v" + lean)
    root = Path(os.environ.get(key, default)).expanduser()
    checker = root / "bin" / "leanchecker"
    if key in os.environ and not checker.is_file():
        raise FileNotFoundError(checker)
    return base, checker if checker.is_file() else None


def check(path, checker):
    def run(*cmd, env=None):
        p = subprocess.run([*cmd, path], env=env, capture_output=True, text=True, timeout=30)
        return p.returncode, p.stdout, p.stderr

    lean = run(checker, "--from-export") if checker else None
    env = {k: v for k, v in os.environ.items() if not k.startswith("BLEAN_")}
    cmd = (env.get("BLEAN") or "./blean", "native", "-j")
    results = {}
    for kernel in ("native", "reference"):
        if kernel == "reference":
            env["BLEAN_REFERENCE"] = "1"
        for workers in WORKERS:
            results[kernel, workers] = run(*cmd, str(workers), env=env)
    return lean, results


class Sets(unittest.TestCase):
    def compare(self, version):
        base, checker = toolchain(version)
        with tempfile.TemporaryDirectory() as folder:
            paths = {}
            for rule, mode in cases(version):
                path = Path(folder) / f"{version}-{rule}-{mode}.ndjson"
                path.write_bytes(make(base, rule, mode))
                paths[rule, mode] = path

            with ThreadPoolExecutor(max_workers=3) as pool:
                runs = pool.map(lambda path: check(path, checker), paths.values())
                for (rule, mode), (lean, results) in zip(paths, runs):
                    with self.subTest(version=version, rule=rule, mode=mode):
                        failed = rejection(version, rule, mode)
                        expected = int(failed is not None)
                        if lean is not None:
                            self.assertEqual(lean[0], expected, lean)
                            message = (f"while replaying declaration '{failed}'" if failed else
                                       "Lean default kernel accepts the solution")
                            self.assertIn(message, lean[1] + lean[2], lean)
                            self.assertNotIn("unknown constant", lean[1] + lean[2], lean)

                        reference = results["reference", 1]
                        status, out, err = reference
                        self.assertEqual(status, expected, reference)
                        if failed:
                            self.assertIn(f"blean: {failed}: ", err)
                            self.assertIn("wrong type", err)
                        else:
                            self.assertRegex(out, r"^checked [1-9]\d* declarations \(Blood\)\n$")
                        # Compare both streams exactly, including the declaration
                        # and failure reason, even when both kernels reject.
                        differences = {k: r for k, r in results.items() if r != reference}
                        self.assertFalse(differences, f"reference {reference}, differences {differences}")

    def test_lean_437(self):
        self.compare("37")

    def test_lean_438(self):
        self.compare("38")


if __name__ == "__main__":
    unittest.main()
