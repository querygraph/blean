#!/usr/bin/env python3
"""Write a valid export whose terms sit under many binders.

The kernel tracks the first 63 variables in scope with a bit mask and the
rest in lists. Few exports go that deep, so this makes some for the fuzzer:

    python3 tools/deep.py --seed 1 --binders 100 --lets 60 out.ndjson
"""

import argparse
import json
import random


class Export:
    def __init__(self):
        self.rows = [{"meta": {"exporter": {"name": "lean4export", "version": "3.2.0"},
                               "format": {"version": "3.2.0"},
                               "lean": {"githash": "0", "version": "4.38.0-rc1"}}},
                     {"in": 1, "str": {"pre": 0, "str": "x"}}]
        self.names, self.terms = 1, {}

    def term(self, kind, value):
        key = json.dumps([kind, value], sort_keys=True)
        if key not in self.terms:
            self.terms[key] = len(self.terms)
            self.rows.append({"ie": self.terms[key], kind: value})
        return self.terms[key]

    def name(self, text):
        self.names += 1
        self.rows.append({"in": self.names, "str": {"pre": 0, "str": text}})
        return self.names


# Terms with variables by level: ("v", level), ("s",), ("a", f, x),
# ("l" or "p", level, type, body), ("t", level, type, value, body).
def build(out, t, depth):
    k = t[0]
    if k == "v":
        return out.term("bvar", depth - 1 - t[1])
    if k == "s":
        return out.term("sort", 0)
    if k == "a":
        f, x = build(out, t[1], depth), build(out, t[2], depth)
        return out.term("app", {"arg": x, "fn": f})
    ty = build(out, t[2], depth)
    if k == "t":
        value, body = build(out, t[3], depth), build(out, t[4], depth + 1)
        return out.term("letE", {"body": body, "name": 1, "nondep": False, "type": ty, "value": value})
    body = build(out, t[3], depth + 1)
    kind = "lam" if k == "l" else "forallE"
    return out.term(kind, {"binderInfo": "default", "body": body, "name": 1, "type": ty})


def declaration(out, rng, name, binders, lets):
    prop = ("s",)
    props, preds, proofs, steps, maps = [], [], [], [], []
    context = []

    def add(ty):
        context.append(ty)
        return ("v", len(context) - 1)

    def statement():
        p = rng.choice(props)
        return ("a", rng.choice(preds), p) if preds and rng.random() < 0.4 else p

    props.append(add(prop))
    while len(context) < binders:
        kind, d = rng.randrange(5), len(context)
        if kind == 0:
            props.append(add(prop))
        elif kind == 1:
            preds.append(add(("p", d, prop, prop)))
        elif kind == 2:
            p = statement()
            proofs.append((add(p), p))
        elif kind == 3:
            p, q = statement(), statement()
            steps.append((add(("p", d, p, q)), p, q))
        elif preds:
            f = rng.choice(preds)
            v = ("v", d)
            maps.append((add(("p", d, prop, ("p", d + 1, v, ("a", f, v)))), f))
    if not proofs:
        p = props[0]
        proofs.append((add(p), p))

    def proof(depth):
        """A proof of some proposition, at `depth` variables in scope."""
        h, p = rng.choice(proofs)
        for _ in range(rng.randrange(4)):
            ways = [s for s in steps if s[1] == p]
            if ways and rng.random() < 0.6:
                f, _, p = rng.choice(ways)
                h = ("a", f, h)
            elif maps:
                g, f = rng.choice(maps)
                h, p = ("a", ("a", g, p), h), ("a", f, p)
            if rng.random() < 0.3:
                h = ("a", ("l", depth, p, ("v", depth)), h)
        return h, p

    n = len(context)
    bound = []
    for d in range(n, n + lets):
        h, p = proof(d)
        bound.append((p, h))
        proofs.append((("v", d), p))
    result, goal = proof(n + lets)
    for d in reversed(range(lets)):
        result = ("t", n + d, *bound[d], result)
    for d in reversed(range(n)):
        result, goal = ("l", d, context[d], result), ("p", d, context[d], goal)
    ty, value = build(out, goal, 0), build(out, result, 0)
    x = out.name(name)
    out.rows.append({"thm": {"all": [x], "levelParams": [], "name": x, "type": ty, "value": value}})


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--seed", type=int, default=1)
    a.add_argument("--binders", type=int, default=100)
    a.add_argument("--lets", type=int, default=60)
    a.add_argument("--declarations", type=int, default=5)
    a.add_argument("out")
    o = a.parse_args()
    rng, out = random.Random(o.seed), Export()
    out.term("sort", 0)
    for i in range(o.declarations):
        declaration(out, rng, f"deep{i}", o.binders, o.lets)
    with open(o.out, "w") as f:
        for r in out.rows:
            f.write(json.dumps(r, sort_keys=True, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
