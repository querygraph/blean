"""Closures of terms that are copies of each other. By Astra (OpenAI Codex).

`fun P Q (_ : Prop) (f : P -> Q -> P) => P` is applied to a proof of
`P -> Q -> P` under many let-bound variables, which stand for P and Q in turn.
The proof's type is a copy of the wanted one also where P and Q changed
places, and then only the values of the variables tell them apart.

In half of the cases the type is `holds (fun _ => P -> Q -> P)` instead, so
that the copies are functions. Those were added later.
"""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


KINDS = ("function type", "function")
DEPTHS = (0, 1, 2, 9, 15, 16, 17, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 78)
LEAN = {"githash": "4b0b4e960f459d46bcc702df65fcda065cba602f", "version": "4.38.0-rc1"}


def export(kind, depth, reverse, shadow, valid):
    rows = [{"meta": {"exporter": {"name": "lean4export", "version": "3.2.0"},
                      "format": {"version": "3.2.0"}, "lean": LEAN}}]
    for i, name in enumerate(("takeLeft", "takeRight", "proofLeft", "checkLeft", "target", "holds"), 1):
        rows.append({"in": i, "str": {"pre": 0, "str": name}})
    rows.append({"il": 1, "succ": 0})
    ids = {}

    def term(kind, value):
        key = (kind, json.dumps(value, sort_keys=True))
        if key not in ids:
            ids[key] = len(ids)
            rows.append({"ie": ids[key], kind: value})
        return ids[key]

    def define(name, ty, value):
        rows.append({"def": {"all": [name], "hints": "opaque", "levelParams": [], "name": name,
                             "safety": "safe", "type": ty, "value": value}})

    def pi(ty, body):
        return term("forallE", {"binderInfo": "default", "body": body, "name": 0, "type": ty})

    def lam(ty, body):
        return term("lam", {"binderInfo": "default", "body": body, "name": 0, "type": ty})

    def var(i):
        return term("bvar", i)

    def call(name, *args):
        f = term("const", {"name": name, "us": []})
        for x in args:
            f = term("app", {"arg": x, "fn": f})
        return f

    prop = term("sort", 0)
    term("sort", 1)
    for j in (1, 2):
        define(j, pi(prop, pi(prop, prop)), lam(prop, lam(prop, var(2 - j))))
    # fun f => f (forall p : Prop, p -> p)
    if kind == "function":
        f = pi(prop, prop)
        define(6, pi(f, prop), lam(f, term("app", {"arg": pi(prop, pi(var(0), var(1))), "fn": var(0)})))

    # P -> Q -> P, where P is variable `i` and Q the one below
    def arrow(i):
        if kind == "function":
            return call(6, lam(prop, pi(var(i + 1), pi(var(i + 1), var(i + 3)))))
        return pi(var(i), pi(var(i), var(i + 2)))

    # fun P Q (a : P) (_ : Q) => a
    proof = arrow(1)
    define(3, pi(prop, pi(prop, proof)), lam(prop, lam(prop, lam(var(1), lam(var(1), var(1))))))
    want = arrow(2)
    define(4, pi(prop, pi(prop, pi(prop, pi(want, prop)))), lam(prop, lam(prop, lam(prop, lam(want, var(3))))))

    # Under P, Q and a proof of one of them come the let-bound variables. The
    # two that are used move further and further apart.
    lets = []
    p, q = (1, 2) if reverse else (2, 1)

    def here():
        return var(p + len(lets)), var(q + len(lets))

    a, b = here()
    lets.append((prop, call(4, a, b, b, call(3, a, b))))
    for j in range(depth):
        if shadow and j == 0:
            lets.append((prop, here()[1]))
            q = -len(lets)
        else:
            lets.append((prop, here()[j % 2]))
    if shadow:
        lets.append((prop, here()[0]))
        p = -len(lets)
    a, b = here()
    lets.append((prop, call(4, a if valid else b, b if valid else a, a, call(3, a, b))))
    body = var(len(lets))
    for ty, value in reversed(lets):
        body = term("letE", {"body": body, "name": 0, "nondep": True, "type": ty, "value": value})
    held = 0 if reverse else 1
    define(5, pi(prop, pi(prop, pi(var(held), var(held + 1)))), lam(prop, lam(prop, lam(var(held), body))))
    return "".join(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n" for row in rows).encode()


def check(case):
    env = {k: v for k, v in os.environ.items() if not k.startswith("BLEAN_")}
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "copies.ndjson"
        path.write_bytes(export(*case))
        cmd = [os.environ.get("BLEAN") or "./blean", "native", "-j", "1", path]
        env["BLEAN_NOTES"] = "1"
        fast = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=30)
        env["BLEAN_REFERENCE"] = "1"
        reference = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=30)
        return fast, reference


class CopiesTests(unittest.TestCase):
    def test_swapped_variables(self):
        cases = list(product(KINDS, DEPTHS, (False, True), (False, True), (True, False)))
        self.assertEqual(len(cases), 288)
        # One checker at a time per thread. Assertions stay on the main thread.
        with ThreadPoolExecutor(max_workers=8) as pool:
            for case, results in zip(cases, pool.map(check, cases)):
                kind, depth, reverse, shadow, valid = case
                for kernel, result in zip(("fast", "reference"), results):
                    with self.subTest(kind=kind, depth=depth, reverse=reverse, shadow=shadow, valid=valid,
                                      kernel=kernel):
                        output = result.stdout + result.stderr
                        self.assertEqual(result.returncode, 0 if valid else 1, output)
                        if valid:
                            self.assertIn(f"checked {5 + (kind == 'function')} declarations", result.stdout)
                            if kernel == "fast":
                                self.assertNotIn("reference kernel:", result.stderr)
                        else:
                            self.assertIn("target: ", output)


if __name__ == "__main__":
    unittest.main()
