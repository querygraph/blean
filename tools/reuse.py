#!/usr/bin/env python3
"""Write small exports that are wrong only if a result is used again in the
wrong place.

The fast kernel remembers values and checked terms by a term and what its
variables and universe parameters stand for. Forgetting one of them would
accept a wrong proof, and few exports would show it. Each case here comes with
a right one that differs in that one thing:

    python3 tools/reuse.py DIRECTORY
"""

import json
import os
import sys

META = {"meta": {"exporter": {"name": "lean4export", "version": "3.2.0"}, "format": {"version": "3.2.0"},
                 "lean": {"githash": "4b0b4e960f459d46bcc702df65fcda065cba602f", "version": "4.38.0-rc1"}}}


class Export:
    """Terms are written with de Bruijn indices and get one id each."""

    def __init__(self):
        self.rows, self.ids = [META], {"name": {"": 0}, "level": {0: 0}, "term": {}}
        self.type = self.sort(1)
        for x in "AB":
            self.axiom(x, self.type)
        self.A, self.B = self.const("A"), self.const("B")
        self.axiom("a", self.A)
        self.axiom("a2", self.A)
        self.axiom("b", self.B)
        self.a, self.a2, self.b = self.const("a"), self.const("a2"), self.const("b")

    def row(self, table, key, tag, value):
        ids = self.ids[table]
        if key not in ids:
            ids[key] = len(ids)
            self.rows.append({tag: ids[key], **value})
        return ids[key]

    def name(self, x):
        above, _, last = x.rpartition(".")
        pre = self.name(above) if above else 0
        return self.row("name", x, "in", {"str": {"pre": pre, "str": last}})

    def level(self, l):
        """A number or the name of a parameter."""
        if isinstance(l, str):
            return self.row("level", l, "il", {"param": self.name(l)})
        return 0 if l == 0 else self.row("level", l, "il", {"succ": self.level(l - 1)})

    def term(self, value):
        return self.row("term", json.dumps(value, sort_keys=True), "ie", value)

    def sort(self, l):
        return self.term({"sort": self.level(l)})

    def var(self, i):
        return self.term({"bvar": i})

    def const(self, x, *us):
        return self.term({"const": {"name": self.name(x), "us": [self.level(u) for u in us]}})

    def app(self, f, *xs):
        for x in xs:
            f = self.term({"app": {"arg": x, "fn": f}})
        return f

    def binder(self, kind, types, body):
        for ty in reversed(types):
            body = self.term({kind: {"binderInfo": "default", "body": body, "name": self.name("x"), "type": ty}})
        return body

    def pi(self, types, body):
        return self.binder("forallE", types, body)

    def lam(self, types, body):
        return self.binder("lam", types, body)

    def let(self, ty, value, body):
        return self.term({"letE": {"body": body, "name": self.name("x"), "nondep": False, "type": ty, "value": value}})

    def axiom(self, x, ty, params=()):
        self.rows.append({"axiom": {"isUnsafe": False, "levelParams": [self.name(u) for u in params],
                                    "name": self.name(x), "type": ty}})

    def define(self, x, ty, value, params=()):
        us = [self.name(u) for u in params]
        self.rows.append({"def": {"all": [self.name(x)], "hints": "abbrev", "levelParams": us, "name": self.name(x),
                                  "safety": "safe", "type": ty, "value": value}})

    def data(self):
        return "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in self.rows).encode()


def equal(e, have, want):
    """End with a proof of what holds for `have`, given as one for `want`."""
    e.axiom("P", e.pi([e.A], e.sort(0)))
    e.axiom("h", e.app(e.const("P"), have))
    e.define("t", e.app(e.const("P"), want), e.const("h"))


def twice(e, n, params=()):
    """Two functions of n arguments with one body, in which a term with all n
    variables stands twice."""
    e.axiom("g", e.pi([e.A, e.A], e.A))
    e.axiom("f", e.pi([e.A] * n, e.A), params)
    x = e.app(e.const("f", *params), *(e.var(n - 1 - i) for i in range(n)))
    body = e.lam([e.A] * n, e.app(e.const("g"), x, x))
    for d in ("d", "d2"):
        e.define(d, e.pi([e.A] * n, e.A), body, params)


def variable(n, i):
    """One of n variables has another value the second time."""
    e = Export()
    twice(e, n)
    xs = [e.a] * n
    ys = [e.a2 if j == i else e.a for j in range(n)]
    equal(e, e.app(e.const("d"), *xs), e.app(e.const("d2"), *ys))
    return e


def universe(n, same):
    """A term with n variables at two universe levels."""
    e = Export()
    twice(e, n, ["u"])
    xs = [e.a] * n
    equal(e, e.app(e.const("d", 0), *xs), e.app(e.const("d2", 0 if same else 1), *xs))
    return e


def domain(same):
    """An argument whose type is the domain, but at another level."""
    e = Export()
    ty = e.pi([e.sort("u")], e.A)
    e.axiom("F", e.pi([ty], e.A), ["u"])
    e.axiom("K", ty, ["u"])
    e.define("t", e.A, e.app(e.const("F", 1 if same else 0), e.const("K", 1)))
    return e


def prefix(same):
    """An application that is typed under one binder and goes on under another."""
    e = Export()
    e.axiom("c", e.pi([e.A, e.A], e.A))
    other = e.A if same else e.B
    e.axiom("q", e.pi([e.pi([e.A], e.A), e.pi([other], e.A)], e.A))

    def go_on(x):
        return e.app(e.const("c"), e.var(0), e.app(e.lam([e.A], e.var(0)), x))
    e.define("t", e.A, e.app(e.const("q"), e.lam([e.A], go_on(e.a)), e.lam([other], go_on(e.a2))))
    return e


def dropped(same, inside):
    """A function that ignores its argument, applied to one of another type."""
    e = Export()
    e.axiom("g", e.pi([e.A, e.A], e.A))
    call = e.app(e.var(0), e.b if same else e.a)
    body = e.app(e.const("g"), call, call) if inside else call
    e.define("t", e.A, e.let(e.pi([e.B], e.A), e.lam([e.B], e.a), body))
    return e


def partial(same, bound):
    """A function of two arguments that gets one."""
    e = Export()
    e.axiom("W", e.pi([e.A], e.A))
    f, xs = e.lam([e.A, e.A], e.a), [e.a, e.a] if same else [e.a]
    if bound:
        t = e.let(e.pi([e.A, e.A], e.A), f, e.app(e.const("W"), e.app(e.var(0), *xs)))
    else:
        t = e.app(e.const("W"), e.app(f, *xs))
    e.define("t", e.A, t)
    return e


def cases():
    """Name, whether it is right, and the export."""
    for n in range(1, 21):
        yield f"variables_{n}", True, variable(n, None)
        for i in range(n):
            yield f"variables_{n}_{i}_wrong", False, variable(n, i)
    for same in (True, False):
        end = "" if same else "_wrong"
        for n in range(21):
            yield f"universe_{n}{end}", same, universe(n, same)
        yield "domain" + end, same, domain(same)
        yield "prefix" + end, same, prefix(same)
        for x in (False, True):
            yield f"dropped_{int(x)}{end}", same, dropped(same, x)
            yield f"partial_{int(x)}{end}", same, partial(same, x)


def main():
    if len(sys.argv) != 2 or sys.argv[1].startswith("-"):
        sys.exit(__doc__)
    for name, ok, e in cases():
        where = os.path.join(sys.argv[1], "good" if ok else "bad")
        os.makedirs(where, exist_ok=True)
        with open(os.path.join(where, name + ".ndjson"), "wb") as f:
            f.write(e.data())


if __name__ == "__main__":
    main()
