"""How a proof is written, in exports of format 3.1.

Take A = Acc.rec on an unknown proof, B = Acc.rec on Acc.intro, and C = 0. B computes
to C and A computes to nothing. A equals B, since two proofs of one proposition are
equal. Lean before 4.38 does not find that A equals C.

So a proof of A = A can be used where B = B is wanted, and can reduce to one of C = C.
For Lean two proofs are equal if it finds their types equal, and it takes the types of
the proofs as written. A step of beta, zeta or delta can change them. In `accepts` below
X and W are what two proofs state as written, and Lean misses the equality only for A
and C, though all the statements are true.

Lean 4.37 also never reduces a proof that a recursor looks at, and there a variable
bound by `let` is a proof without a constructor.

The first exports have the doubtful steps in declarations of their own, and the last one
compares the two. That is where a kernel that remembers equal things can go wrong.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
import unittest

from test_sets import Export, check, on_proof, toolchain

FORMS = ("beta", "let", "betaLet", "proj", "cast", "def", "thm", "thmApp")
PLACES = ("argument", "local", "function", "localFunction", "type", "binder")


def fits(x, y):
    return {x, y} != {"A", "C"}


class World:
    """A fresh export with A, B and C."""

    def __init__(self, base):
        self.e = e = Export(base)
        self.nat, a, b, c = on_proof(e, "elimDef")
        self.v = dict(A=a, B=b, C=c)
        self.other = self.states("C")

    def states(self, x):
        return self.e.eq(self.nat, self.v[x], self.v[x])

    def refl(self, x):
        return self.e.refl(self.nat, self.v[x])

    def both(self, p):
        return self.e.app(self.e.const("And"), p, self.other)

    def pair(self, p, h):
        return self.e.app(self.e.const("And.intro"), p, self.other, h, self.refl("C"))

    def first(self, h):
        return self.e.expr(proj=dict(typeName=self.e.ids["And"], idx=0, struct=h))

    def proof(self, form, ty, value):
        """A proof written with the type `ty` that reduces to `value`."""
        e, x = self.e, self.e.var(0)
        if form == "beta":
            return e.app(e.lam(ty, x), value)
        if form == "let":
            return e.let(ty, value, x)
        if form == "betaLet":
            return e.app(e.lam(ty, e.let(ty, x, x)), value)
        if form == "proj":
            return self.first(self.pair(ty, value))
        if form == "cast":
            c, n = self.v["C"], self.nat
            motive = e.lam(n, e.lam(e.eq(n, c, x), ty))
            return e.app(e.const("Eq.rec", 0, e.one), n, c, motive, value, c, self.refl("C"))
        if form == "def":
            return e.app(e.decl("same", e.pi(ty, ty), e.lam(ty, x), "def"), value)
        if form == "thm":
            return e.decl("known", ty, value, "thm")
        assert form == "thmApp"
        known = e.decl("known", e.pi(self.nat, ty), e.lam(self.nat, value), "thm")
        return e.app(known, self.v["C"])

    def compare(self, place, want, proofs):
        """Two definitions that use the proofs in one place, and their equality."""
        e, n, x = self.e, self.nat, self.e.var(0)
        use = e.pi(want, n)
        if place in ("function", "localFunction"):
            use, proofs = e.pi(e.pi(n, want), n), [e.lam(n, p) for p in proofs]
        if place.startswith("local"):
            ty, sides = e.pi(use, n), [e.lam(use, e.app(x, p)) for p in proofs]
        else:
            f = e.decl("use", use)
            ty, sides = n, [e.app(f, p) for p in proofs]
            if place == "type":
                prop = e.expr(sort=0)
                g = e.decl("R", e.pi(n, prop))
                ty, sides = prop, [e.app(g, s) for s in sides]
            if place == "binder":
                g = e.decl("over", e.pi(e.pi(want, n), n))
                sides = [e.app(g, e.lam(want, s)) for s in sides]
        left, right = [e.decl(f"side{i}", ty, s, "def") for i, s in enumerate(sides)]
        if place == "type":
            e.decl("target", right, e.decl("given", left), "thm")
        else:
            e.decl("target", e.eq(ty, left, right), e.refl(ty, left), "thm")

    def probe(self, left, right):
        """A term of type Nat that checks if `left` and `right` are equal."""
        e, n = self.e, self.nat
        if "probe" not in e.ids:
            e.decl("probe", e.pi(n, e.pi(n, e.pi(e.eq(n, e.var(1), e.var(0)), n))))
        return e.app(e.const("probe"), left, right, e.refl(n, left))


def written(base):
    """A proof with another type than what it reduces to, in every place."""
    # The wanted type, the one written, that of the value, and the other proof's.
    for place in PLACES:
        for form in FORMS:
            for want, x, v, w in ("BABC", "BCBA", "ABBA", "BABB", "CBBC", "BCCB"):
                g = World(base)
                p = g.proof(form, g.states(x), g.refl(v))
                g.compare(place, g.states(want), [p, g.refl(w)])
                yield f"{place}-{form}-{want}{x}{v}{w}", g.e, fits(x, w)


def inside(base):
    """The proof is a field of a pair that takes steps to reduce."""
    for place in ("argument", "function", "local", "localFunction"):
        for form in ("beta", "let", "def", "thm"):
            for want, x, z, y, v in ("BABCC", "BCBAA", "BABBC", "BCCBA"):
                g = World(base)
                pair = g.pair(g.states(y), g.refl(v))
                step = g.proof("beta", g.both(g.states(z)), pair)
                p = g.first(g.proof(form, g.both(g.states(x)), step))
                g.compare(place, g.states(want), [p, g.first(pair)])
                yield f"{place}-{form}-{want}{x}{z}{y}{v}", g.e, fits(x, y)


def variables(base):
    """A let gives its variable the type that it states."""
    types = [(t, x, v) for t in "AB" for x in "ABC" for v in "ABC" if fits(x, v)]
    for want, x, v in types:
        for w in "ABC":
            # let h : X = X := rfl V; foo h : Q (rfl W)
            g = World(base)
            e, h = g.e, g.e.var(0)
            dom = g.states(want)
            q = e.decl("Q", e.pi(dom, e.expr(sort=0)))
            foo = e.decl("foo", e.pi(dom, e.app(q, h)))
            body = e.let(g.states(x), g.refl(v), e.app(foo, h))
            e.decl("target", e.app(q, g.refl(w)), body, "thm")
            # The type of the let is Q (rfl V).
            ok = fits(want, x) and fits(want, w) and fits(v, w)
            yield f"scope-{want}{x}{v}{w}", e, ok
    for shape in ("probe", "second", "alias", "pair", "unfold", "inductive"):
        for want, x, v, w in ("BABC", "BCBA", "BABB", "BABA", "ABBA", "BBAC"):
            g = World(base)
            e, h, n = g.e, g.e.var(0), g.nat
            dom, ty, r = g.states(want), g.states(x), g.refl(v)
            use = e.decl("use", e.pi(dom, n))
            test = g.probe(e.app(use, h), e.app(use, g.refl(w)))
            ok = fits(x, w)
            if shape == "probe" or shape == "inductive":
                body = e.let(ty, r, test)
            elif shape == "second":
                body = e.let(n, g.v["C"], e.let(ty, r, test))
            elif shape == "alias":
                # The second variable states the type of the first one's value.
                body = e.let(ty, r, e.let(g.states(v), h, test))
                ok = fits(v, w)
            elif shape == "pair":
                body = e.let(g.both(ty), g.pair(g.states(v), r),
                             g.probe(e.app(use, g.first(h)), e.app(use, g.refl(w))))
            else:
                fn = e.pi(dom, n)
                f = e.decl("outer", e.pi(fn, n), e.lam(fn, e.let(ty, r, e.app(e.var(1), h))), "def")
                body = g.probe(e.app(f, use), e.app(use, g.refl(w)))
                # Unfolding takes the let away and puts the value in its place.
                ok = fits(v, w)
            if shape == "inductive":
                e.rows.append(holder(e, body))
            else:
                e.decl("target", n, body, "def")
            yield f"{shape}-{want}{x}{v}{w}", e, ok


def values(base):
    """Where the value of a let is asked for, its variable stands for it."""
    for shape in ("bare", "field", "fieldOf", "apply", "domain", "successor", "sum", "count",
                  "chain", "outside"):
        for v, w in ("BC", "CB", "BB", "AB", "AC", "CA"):
            g = World(base)
            e, n, x = g.e, g.nat, g.e.var(0)
            c, value, other = g.v["C"], g.v[v], g.v[w]
            pair, two = e.app(e.const("Prod.mk", 0, 0), n, n), e.app(e.const("Prod", 0, 0), n, n)
            succ, one = e.const("Nat.succ"), e.expr(natVal="1")
            ok = fits(v, w)

            def field(p):
                return e.expr(proj=dict(typeName=e.ids["Prod"], idx=0, struct=p))

            if shape == "bare":
                body = e.let(n, value, g.probe(x, other))
            elif shape == "field":
                # A step inside the scope leads to the variable: ⟨x, 0⟩.1 is x.
                body = e.let(n, value, g.probe(field(e.app(pair, x, c)), other))
            elif shape == "fieldOf":
                body = e.let(two, e.app(pair, value, c), g.probe(field(x), other))
            elif shape == "apply":
                body = e.let(e.pi(n, n), e.lam(n, x), g.probe(e.app(x, value), other))
            elif shape == "domain":
                # let T := Nat → Nat; (fun f : T => f V) (fun x => x)
                call = e.app(e.lam(x, e.app(x, value)), e.lam(n, x))
                body = e.let(e.expr(sort=e.one), e.pi(n, n), g.probe(call, other))
            elif shape == "successor":
                body = e.let(n, value, g.probe(e.app(succ, x), e.app(succ, other)))
            elif shape == "sum":
                # On the way through Nat.add both sides unfold. Then B is C, and A equals neither.
                body = e.let(n, one, g.probe(e.app(e.const("Nat.add"), value, x), e.app(succ, other)))
                ok = "A" not in v + w
            elif shape == "count":
                # Nat.rec V (fun _ y => y) 1
                motive, minor = e.lam(n, n), e.lam(n, e.lam(n, x))
                count = e.app(e.const("Nat.rec", e.one), motive, value, minor, x)
                body = e.let(n, one, g.probe(count, other))
            elif shape == "chain":
                body = e.let(n, value, e.let(n, x, e.let(n, x, g.probe(x, other))))
            else:
                # The type of a let can mention its variables, and here one more around it:
                # fun y => let a := y; let b := a; let c := V; all b c. Wanted is ∀ y, P y W.
                p = e.decl("P", e.pi(n, e.pi(n, e.expr(sort=0))))
                known = e.decl("all", e.pi(n, e.pi(n, e.app(p, e.var(1), x))))
                body = e.let(n, x, e.let(n, x, e.let(n, value, e.app(known, e.var(1), x))))
                e.decl("target", e.pi(n, e.app(p, x, other)), e.lam(n, body), "thm")
            if shape != "outside":
                e.decl("target", n, body, "def")
            yield f"{shape}-{v}{w}", e, ok


def holder(e, term):
    """inductive target : Type | mk (h : term = term) : target"""
    names = {}
    for key, text, parent in (("t", "target", None), ("m", "mk", "t"), ("r", "rec", "t"),
                              ("u", "u", None)):
        names[key] = i = e.next_name
        e.next_name += 1
        e.ids[text if parent is None else "target." + text] = i
        e.rows.append({"in": i, "str": dict(pre=names[parent] if parent else 0, str=text)})
    level = max(r["il"] for r in e.rows if "il" in r) + 1
    e.rows.append({"il": level, "param": names["u"]})
    ty, sort, v = e.const("target"), e.expr(sort=e.one), e.var
    field, mk = e.eq(e.nat, term, term), e.const("target.mk")
    motive = e.pi(ty, e.expr(sort=level))
    minor = e.pi(field, e.app(v(1), e.app(mk, v(0))))
    rec = e.pi(motive, e.pi(minor, e.pi(ty, e.app(v(2), v(0)))))
    rule = e.lam(motive, e.lam(minor, e.lam(field, e.app(v(1), v(0)))))
    group = dict(all=[names["t"]], isUnsafe=False)
    return dict(inductive=dict(
        types=[dict(group, name=names["t"], type=sort, levelParams=[], ctors=[names["m"]],
                    numParams=0, numIndices=0, numNested=0, isRec=False, isReflexive=False)],
        ctors=[dict(name=names["m"], type=e.pi(field, ty), levelParams=[], induct=names["t"],
                    cidx=0, numParams=0, numFields=1, isUnsafe=False)],
        recs=[dict(group, name=names["r"], type=rec, levelParams=[names["u"]], numParams=0,
                   numIndices=0, numMotives=1, numMinors=1, k=False,
                   rules=[dict(ctor=names["m"], nfields=1, rhs=rule)])]))


def majors(base):
    """A recursor looks at a proof. Lean 4.37 wants to see a constructor written there,
    or that the type says it all, as it does for And and Eq."""
    forms = ("plain", *FORMS, "scope", "scopeRedex", "scopeAlias", "scopeOther", "scopeFunction",
             "scopePair", "applied")
    for family in ("Acc", "And", "Both", "Eq"):
        for form in forms:
            for flip in (False, True):
                g = World(base)
                e, n, h = g.e, g.nat, g.e.var(0)
                zero, prop = e.zero, e.expr(sort=0)
                acc = e.app(e.const("Acc", e.one), n, e.const("rel"), zero)
                intro = e.app(e.const("Acc.intro", e.one), n, e.const("rel"), zero, e.const("sub"))
                if family == "Acc":
                    ty, value = acc, intro

                    def go(p):
                        return e.app(e.const("go"), p)
                elif family == "Eq":
                    ty, value = g.other, g.refl("C")
                    motive = e.lam(n, e.lam(e.eq(n, g.v["C"], h), n))

                    def go(p):
                        return e.app(e.const("Eq.rec", e.one, e.one), n, g.v["C"], motive, zero,
                                     g.v["C"], p)
                else:
                    # `Both` has a proof of Acc in its first field and looks at that.
                    left, one = (acc, intro) if family == "Both" else (g.other, g.refl("C"))
                    ty = e.app(e.const("And"), left, g.other)
                    value = e.app(e.const("And.intro"), left, g.other, one, g.refl("C"))
                    inner = e.app(e.const("go"), e.var(1)) if family == "Both" else zero
                    minor = e.lam(left, e.lam(g.other, inner))

                    def go(p):
                        return e.app(e.const("And.rec", e.one), left, g.other, e.lam(ty, n), minor, p)

                def test(p):
                    return g.probe(*((zero, go(p)) if flip else (go(p), zero)))

                if form == "plain":
                    body = test(value)
                elif form == "scope":
                    body = e.let(ty, value, test(h))
                elif form == "scopeRedex":
                    body = e.let(ty, value, test(e.app(e.lam(ty, h), h)))
                elif form == "scopeAlias":
                    body = e.let(ty, value, e.let(ty, h, test(h)))
                elif form == "scopeOther":
                    # The let has nothing to do with it.
                    body = e.let(ty, value, test(value))
                elif form == "scopeFunction":
                    body = e.let(e.pi(n, ty), e.lam(n, value), test(e.app(h, zero)))
                elif form == "scopePair":
                    pair = e.app(e.const("And.intro"), ty, g.other, value, g.refl("C"))
                    body = e.let(e.app(e.const("And"), ty, g.other), pair, test(g.first(h)))
                elif form == "applied":
                    body = e.app(e.lam(ty, test(h)), value)
                else:
                    body = test(g.proof(form, ty, value))
                e.decl("target", n, body, "def")
                ok = family in ("And", "Eq") or form in ("plain", "scopeOther")
                yield f"{family}-{form}-{int(flip)}", e, ok


class Proofs(unittest.TestCase):
    def compare(self, cases):
        base, checker = toolchain("37")
        with tempfile.TemporaryDirectory() as folder:
            paths, wanted = [], []
            for name, e, ok in cases(base):
                path = Path(folder) / f"{name}.ndjson"
                path.write_bytes(e.data())
                paths.append(path)
                wanted.append(int(not ok))
            self.assertEqual(len(set(paths)), len(paths))
            with ThreadPoolExecutor(max_workers=3) as pool:
                runs = pool.map(lambda path: check(path, checker), paths)
                for path, expected, (lean, results) in zip(paths, wanted, runs):
                    with self.subTest(case=path.stem):
                        if lean is not None:
                            self.assertEqual(lean[0], expected, lean)
                            if expected:
                                self.assertIn("while replaying declaration 'target'", lean[2] + lean[1])
                        reference = results["reference", 1]
                        self.assertEqual(reference[0], expected, reference)
                        if expected:
                            self.assertIn("blean: target: ", reference[2])
                        differences = {k: r for k, r in results.items() if r != reference}
                        self.assertFalse(differences, f"reference {reference}")

    def test_written(self):
        self.compare(written)

    def test_inside(self):
        self.compare(inside)

    def test_variables(self):
        self.compare(variables)

    def test_values(self):
        self.compare(values)

    def test_majors(self):
        self.compare(majors)


if __name__ == "__main__":
    unittest.main()
