"""Nested function types across an interrupted comparison. By Astra (OpenAI Codex).

A guess comparing two arguments of ignoreArg can run out of its 4,096 steps
inside a long chain of function types. The sorts seen there must not change
the sort of the enclosing function type when checking resumes.
"""
from concurrent.futures import ThreadPoolExecutor
from itertools import count, product
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


LENGTHS = (16, 4086, 4089, 4090, 4091, 4092, 4093, 4094, 4095, 4096, 4097, 4900)
SORTS = ((0, 1), (1, 0), (0, 3), (3, 1))


def export(length, inside, outside, position, valid):
    rows = ['{"meta":{"format":{"version":"3.2.0"}}}']
    ids = count()

    def emit(row):
        rows.append(json.dumps(row, sort_keys=True, separators=(",", ":")))

    def term(kind, value):
        i = next(ids)
        emit({"ie": i, kind: value})
        return i

    def pi(domain, body):
        # Write the two million identical-shaped binders directly to keep the sweep short.
        i = next(ids)
        rows.append(f'{{"forallE":{{"binderInfo":"default","body":{body},"name":0,"type":{domain}}},"ie":{i}}}')
        return i

    def let(ty, value, body):
        return term("letE", {"body": body, "name": 0, "nondep": True, "type": ty, "value": value})

    def define(name, ty, value):
        emit({"def": {"all": [name], "hints": "opaque", "levelParams": [], "name": name,
                      "safety": "safe", "type": ty, "value": value}})

    for i, name in enumerate(("ignoreArg", "witness", "outer"), 1):
        emit({"in": i, "str": {"pre": 0, "str": name}})
    for i in range(1, 5):
        emit({"il": i, "succ": i - 1})
    sorts = [term("sort", i) for i in range(5)]
    prop, one = sorts[:2]
    arg, ty = sorts[inside:inside + 2]

    # ignoreArg takes a type and always returns Prop. The let delays the chain.
    define(1, pi(ty, one), term("lam", {"binderInfo": "default", "body": prop, "name": 0, "type": ty}))
    ignore = term("const", {"name": 1, "us": []})
    chain = arg
    for _ in range(length):
        chain = pi(pi(arg, arg), chain)
    witness_ty = term("app", {"arg": let(one, prop, chain), "fn": ignore})
    emit({"axiom": {"isUnsafe": False, "levelParams": [], "name": 2, "type": witness_ty}})

    # Checking witness against ignoreArg arg starts the nested comparison.
    witness = term("const", {"name": 2, "us": []})
    tail = let(term("app", {"arg": arg, "fn": ignore}), witness, prop)
    if position == "domain":
        tail = pi(tail, prop)
    elif position == "nested":
        tail = pi(pi(prop, tail), prop)
    # In all three positions the result lives in Sort (outside + 1).
    outer = pi(sorts[outside], tail)
    define(3, sorts[1 + (outside if valid else inside)], outer)
    return ("\n".join(rows) + "\n").encode()


def check(case):
    env = {k: v for k, v in os.environ.items() if not k.startswith("BLEAN_")}
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "outer.ndjson"
        path.write_bytes(export(*case))
        cmd = [os.environ.get("BLEAN") or "./blean", "native", "-j", "1", path]
        env["BLEAN_NOTES"] = "1"
        fast = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=30)
        env["BLEAN_REFERENCE"] = "1"
        reference = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=30)
        return fast, reference


class NestedTests(unittest.TestCase):
    def test_nested_sorts(self):
        cases = [(n, a, b, pos, ok) for n, (a, b), pos, ok in
                 product(LENGTHS, SORTS, ("tail", "domain", "nested"), (True, False))]
        self.assertEqual(len(cases), 288)
        # One single-worker checker at a time per thread. Assertions stay on the main thread.
        with ThreadPoolExecutor(max_workers=8) as pool:
            for case, results in zip(cases, pool.map(check, cases)):
                n, a, b, pos, valid = case
                for kernel, result in zip(("fast", "reference"), results):
                    with self.subTest(length=n, inside=a, outside=b, position=pos, valid=valid, kernel=kernel):
                        output = result.stdout + result.stderr
                        self.assertEqual(result.returncode, 0 if valid else 1, output)
                        self.assertIn(f"{kernel} kernel: 3 tasks", result.stderr)
                        if valid:
                            self.assertIn("checked 3 declarations", result.stdout)
                            if kernel == "fast":
                                self.assertNotIn("reference kernel:", result.stderr)
                        else:
                            self.assertIn("outer: value has the wrong type", output)


if __name__ == "__main__":
    unittest.main()
