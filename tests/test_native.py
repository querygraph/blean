"""The native export checker: verdicts, framing, both readers, both kernels.

Needs no network and no other checker. Every case runs with the default and
the reference kernel, at one and eight workers.
"""
import json
import lzma
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import reuse

META = ('{"meta":{"exporter":{"name":"lean4export","version":"3.2.0"},"format":{"version":"3.2.0"},'
        '"lean":{"githash":"4b0b4e960f459d46bcc702df65fcda065cba602f","version":"4.38.0-rc1"}}}')
ROWS = ['{"in":1,"str":{"pre":0,"str":"basicDef"}}', '{"il":1,"succ":0}', '{"ie":0,"sort":1}', '{"ie":1,"sort":0}']
CHUNK = 2 << 20


def definition(name, type, value, params=()):
    return json.dumps({"def": {"all": [name], "hints": "opaque", "levelParams": list(params), "name": name,
                               "safety": "safe", "type": type, "value": value}}, separators=(",", ":"))


# basicDef : Type := Prop is right, basicDef : Type 1 := Prop is not.
CONTROL = [META, *ROWS, definition(1, 0, 1)]
WRONG = [META, *ROWS, '{"il":2,"succ":1}', '{"ie":2,"sort":2}', definition(1, 2, 1)]
SWAPPED = [l.replace('{"ie":2,"sort":2}', '{"sort":2,"ie":2}') for l in WRONG]


def text(lines):
    return ("\n".join(lines) + "\n").encode()


class NativeTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path = Path(self.dir.name) / "input.ndjson"

    def native(self, data, jobs="8", **extra):
        self.path.write_bytes(data)
        env = {k: v for k, v in os.environ.items() if not k.startswith("BLEAN_")}
        return subprocess.run(["./blean", "native", "-j", jobs, self.path], capture_output=True, text=True,
                              env=dict(env, **extra), timeout=60)

    def check(self, data, status, message=""):
        for jobs in ("1", "8"):
            for extra in ({}, {"BLEAN_REFERENCE": "1"}):
                with self.subTest(jobs=jobs, **extra):
                    r = self.native(data, jobs, **extra)
                    self.assertEqual(r.returncode, status, r.stdout + r.stderr)
                    self.assertIn(message, r.stdout + r.stderr)

    def readers(self, data):
        return self.native(data, BLEAN_COMPARE_READERS="1").stdout.strip()

    def test_a_definition_and_its_wrong_type(self):
        self.check(text(CONTROL), 0, "checked 1 declarations")
        self.check(text(WRONG), 1, "basicDef: value has the wrong type")

    def test_key_order_does_not_matter(self):
        # The fast reader once gave the last term here the id of the first.
        self.check(text(SWAPPED), 1, "basicDef: value has the wrong type")
        self.assertEqual(self.readers(text(SWAPPED)), "readers: strict only")
        self.assertEqual(self.readers(text(CONTROL)), "readers: same")

    def test_each_record_alone_in_another_form(self):
        for lines, status in ((CONTROL, 0), (WRONG, 1)):
            for i in range(1, len(lines)):
                row = json.loads(lines[i])
                back = json.dumps(dict(reversed(row.items())), separators=(",", ":"))
                for other in (back, json.dumps(row), " " + lines[i]):
                    with self.subTest(line=i, other=other):
                        r = self.native(text([*lines[:i], other, *lines[i + 1:]]))
                        self.assertEqual(r.returncode, status, r.stdout + r.stderr)

    def test_a_wrong_definition_is_found_when_another_needs_the_reference(self):
        # `extra` has more universe parameters than the fast kernel takes.
        names = [f'{{"in":{i},"str":{{"pre":0,"str":"u{i}"}}}}' for i in range(3, 132)]
        more = ['{"in":2,"str":{"pre":0,"str":"extra"}}', *names, definition(2, 0, 1, range(3, 132))]
        good = self.native(text(CONTROL + more), BLEAN_NOTES="1")
        self.assertEqual(good.returncode, 0, good.stderr)
        self.assertIn("reference kernel: 1 tasks", good.stderr)
        for lines in (WRONG, SWAPPED):
            self.check(text(lines + more), 1, "basicDef: value has the wrong type")

    def test_framing(self):
        self.check(text([ROWS[0], META, *CONTROL[2:]]), 1, "export without a header")
        self.check("\n".join(CONTROL).encode() + b"\0other\n", 1, "malformed export")
        self.check(text(CONTROL[:2] + ["\0"] + CONTROL[2:]), 1, "malformed export")
        self.check(text([CONTROL[0], CONTROL[1], CONTROL[2] + "\0", *CONTROL[3:]]), 1, "malformed export")
        self.check(text(CONTROL + [META]), 2, "unknown record")
        self.check(b"", 1, "empty export")
        # An escaped zero is a legal part of a name.
        self.check(text(CONTROL).replace(b"basicDef", b"basic\\u0000Def"), 0)
        twice = META.replace('"format":', '"format":{"version":"3.1.0"},"format":')
        self.check(text([twice, *CONTROL[1:]]), 2, "repeated export format")

    def test_line_and_variable_limits(self):
        for blank in ("", " ", "\t", "\r"):
            for i in (0, 2, len(CONTROL)):
                with self.subTest(blank=blank, at=i):
                    self.check(text([*CONTROL[:i], blank, *CONTROL[i:]]), 1, "malformed export")
        for i in (1048574, 1048575, 1048576):
            with self.subTest(index=i):
                line = '{"bvar":%d,"ie":2}' % i
                self.check(text([*CONTROL[:-1], line, CONTROL[-1]]), int(i >= 1048575))

    def test_format_specific_reader_rules(self):
        old = META.replace("3.2.0", "3.1.0").replace("4.38.0-rc1", "4.37.0")
        for meta in (old, META):
            strict = int(meta == META)
            for line in ('{"ie":4000000000,"sort":1}', '{"il":3,"succ":1}',
                         '{"in":3,"str":{"pre":0,"str":"next"}}'):
                with self.subTest(strict=strict, line=line):
                    self.check(text([meta, *ROWS, line, CONTROL[-1]]), strict)
            for escape in (r"\ud800", r"\udfff", r"\ud801\udc01"):
                with self.subTest(strict=strict, escape=escape):
                    m = meta.replace("4b0b4e96", escape)
                    self.check(text([m, *CONTROL[1:]]), 0 if len(escape) == 12 else strict)

    def test_quotient_names(self):
        # 4.37 checks these three names against the built-in package
        # after replay. A name with no declaration is fine in either format.
        old = META.replace("3.2.0", "3.1.0").replace("4.38.0-rc1", "4.37.0")
        root = '{"in":1,"str":{"pre":0,"str":"Quot"}}'
        for meta in (old, META):
            for suffix in ("lift", "ind", "mk", "other"):
                with self.subTest(old=meta == old, suffix=suffix):
                    name = '{"in":2,"str":{"pre":1,"str":"%s"}}' % suffix
                    lines = [meta, root, name, *ROWS[1:]]
                    self.check(text(lines), 0)
                    self.check(text([*lines, definition(2, 0, 1)]), int(meta == old and suffix != "other"))

    def test_ids(self):
        self.check(text([*CONTROL[:-1], ROWS[3], CONTROL[-1]]), 1, "duplicate id")
        self.check(text([*CONTROL[:-1], '{"app":{"arg":0,"fn":3},"ie":2}', CONTROL[-1]]), 1, "undefined id")
        gaps = [l.replace('"ie":1', '"ie":90000') for l in CONTROL[:-1]] + [definition(1, 0, 90000)]
        self.check(text(gaps), 1, "out of order id")
        legacy = META.replace("3.2.0", "3.1.0").replace("4.38.0-rc1", "4.37.0")
        self.check(text([legacy, *gaps[1:]]), 0)
        # Two ids for one term.
        self.check(text([*CONTROL[:-1], '{"ie":2,"sort":0}', definition(1, 0, 2)]), 0)

    def test_records_across_the_chunks_of_the_reader(self):
        size = len(text(WRONG[:1]))
        for lines, status in ((CONTROL, 0), (WRONG, 1), (SWAPPED, 1)):
            for back in (0, 1, 5, 40, 41, 60, 100, 200):
                # One long name moves what follows to the edge of a chunk.
                head = '{"in":1,"str":{"pre":0,"str":"'
                pad = head + "x" * (CHUNK - size - back - len(head) - 4) + '"}}'
                rest = [l.replace('{"in":1,', '{"in":2,').replace('"name":1', '"name":2').replace('"all":[1]', '"all":[2]')
                        for l in lines[1:]]
                data = text([lines[0], pad, *rest])
                with self.subTest(back=back, status=status):
                    r = self.native(data)
                    self.assertEqual(r.returncode, status, (r.stdout + r.stderr)[-300:])
                    if lines is not SWAPPED:
                        self.assertEqual(self.readers(data), "readers: same")

    def test_unknown_string_type_is_declined(self):
        # A String that holds data, but is not that of any known version.
        self.check(Path("tests/native/unknown-string.ndjson").read_bytes(), 2, "not one of a known Lean version")

    def test_a_block_without_recursors_is_declined(self):
        block = {"inductive": {"ctors": [], "recs": [], "types": [{
            "all": [1], "ctors": [], "hasEta": False, "hasLargeElim": True, "hasProjections": False,
            "isImpredicative": False, "isK": False, "isRec": False, "isUnsafe": False, "levelParams": [], "name": 1,
            "numIndices": 0, "numNested": 0, "numParams": 0, "type": 0}]}}
        self.check(text([META, *ROWS, json.dumps(block, separators=(",", ":"))]), 2, "without recursors")

    def test_a_recursor_on_a_proof_of_a_structure(self):
        # T : Prop has one constructor, with a proof as its only field. Lean 4.37
        # and 4.38 take any proof of T for the constructor applied to its
        # projection. 4.35 and 4.36 do not, but older exports are checked by the
        # rules of 4.37, and one of 4.34 (navier-stokes-euler) needs this.
        for old in (False, True):
            e = reuse.Export()
            e.axiom("p", e.sort(0))
            p, T, v = e.const("p"), e.const("T"), e.var
            u, prop = e.sort("u"), e.sort(0)
            motive, minor = e.pi([T], u), e.pi([p], e.app(v(1), e.app(e.const("T.mk"), v(0))))
            rec = e.pi([motive, minor, T], e.app(v(2), v(0)))
            rhs = e.lam([motive, minor, p], e.app(v(1), v(0)))
            t, mk, r = e.name("T"), e.name("T.mk"), e.name("T.rec")
            flags = {"isReflexive": False} if old else {
                "hasEta": True, "hasLargeElim": True, "hasProjections": True, "isImpredicative": False, "isK": False}
            same = {"isUnsafe": False, "numParams": 0}
            e.rows.append({"inductive": {
                "ctors": [{"cidx": 0, "induct": t, "levelParams": [], "name": mk, "numFields": 1, "type": e.pi([p], T), **same}],
                "recs": [{"all": [t], "k": False, "levelParams": [e.name("u")], "name": r, "numIndices": 0, "numMinors": 1,
                          "numMotives": 1, "rules": [{"ctor": mk, "nfields": 1, "rhs": rhs}], "type": rec, **same}],
                "types": [{"all": [t], "ctors": [mk], "isRec": False, "levelParams": [], "name": t, "numIndices": 0,
                           "numNested": 0, "type": prop, **flags, **same}]}})
            e.axiom("s", T)
            step = e.app(e.const("T.rec", 1), e.lam([T], e.A), e.lam([p], e.a), e.const("s"))
            reuse.equal(e, step, e.a)
            data = e.data()
            if old:
                data = data.replace(b'"3.2.0"', b'"3.1.0"').replace(b"4.38.0-rc1", b"4.37.0")
            with self.subTest(old=old):
                self.check(data, 0, "checked")

    def test_a_family_with_other_parameters_that_reduces_away(self):
        # T (p : Type) : Type, whose field has the type (fun _ => A) (T p). Lean
        # rejects T (T p) there, though the field's type is A all the same.
        for right in (True, False):
            e = reuse.Export()
            T, v, ty = e.const("T"), e.var, e.type

            def field(p):
                return e.app(e.lam([ty], e.A), e.app(T, p if right else e.app(T, p)))
            motive = e.pi([e.app(T, v(0))], e.sort("u"))
            minor = e.pi([field(v(1))], e.app(v(1), e.app(e.const("T.mk"), v(2), v(0))))
            rec = e.pi([ty, motive, minor, e.app(T, v(2))], e.app(v(2), v(0)))
            rhs = e.lam([ty, motive, minor, field(v(2))], e.app(v(1), v(0)))
            t, mk, r = e.name("T"), e.name("T.mk"), e.name("T.rec")
            same = {"isUnsafe": False, "numParams": 1}
            e.rows.append({"inductive": {
                "ctors": [{"cidx": 0, "induct": t, "levelParams": [], "name": mk, "numFields": 1,
                           "type": e.pi([ty, field(v(0))], e.app(T, v(1))), **same}],
                "recs": [{"all": [t], "k": False, "levelParams": [e.name("u")], "name": r, "numIndices": 0,
                          "numMinors": 1, "numMotives": 1, "rules": [{"ctor": mk, "nfields": 1, "rhs": rhs}],
                          "type": rec, **same}],
                "types": [{"all": [t], "ctors": [mk], "hasEta": False, "hasLargeElim": True, "hasProjections": True,
                           "isImpredicative": False, "isK": False, "isRec": True, "levelParams": [], "name": t,
                           "numIndices": 0, "numNested": 0, "type": e.pi([ty], ty), **same}]}})
            with self.subTest(right=right):
                self.check(e.data(), 0 if right else 1, "checked" if right else "block's parameters")

    def test_short_batches_cover_tail_and_report_first_error(self):
        # At eight workers there are four tasks per batch and a short tail.
        rows = [META, *ROWS]
        for i in range(1, 132):
            if i > 1:
                rows.append(json.dumps({"in": i, "str": {"pre": 0, "str": f"d{i}"}}, separators=(",", ":")))
            rows.append(definition(i, 0, 1))
        self.check(text(rows), 0, "checked 131 declarations")
        rows[-1] = definition(131, 0, 0)
        self.check(text(rows), 1, "d131: value has the wrong type")
        rows[-7] = definition(128, 0, 0)
        self.check(text(rows), 1, "d128: value has the wrong type")

    def test_order_of_declarations(self):
        # Lean's own replay would first add what a declaration needs.
        early = ['{"in":2,"str":{"pre":0,"str":"B"}}', '{"const":{"name":1,"us":[]},"ie":2}', definition(2, 0, 2)]
        self.check(text([*CONTROL[:-1], *early, CONTROL[-1]]), 1, "B: unknown constant basicDef")
        self.check(text([*CONTROL, *early]), 0, "checked 2 declarations")

    def test_mutated_proof(self):
        export = subprocess.run(["./blean", "export", "examples/Core.lean"], capture_output=True, text=True, check=True)
        self.check(export.stdout.encode(), 0)
        rows = list(map(json.loads, export.stdout.splitlines()))
        proof = next(row["thm"] for row in reversed(rows) if "thm" in row)
        proof["value"] = proof["type"]
        self.check(text(json.dumps(r, separators=(",", ":")) for r in rows), 1)

    def test_reserved_words(self):
        source = Path(self.dir.name) / "Word.lean"
        for word, status in (("fine", 0), ("match", 1), ("end", 1), ("namespace", 1), ("structure", 1)):
            source.write_text(f"prelude\ndef {word} : Type := Prop\n")
            r = subprocess.run(["./blean", "native", source], capture_output=True, text=True)
            self.assertEqual(r.returncode, status, word + r.stderr)

    def test_long_lines_and_the_end_of_the_file(self):
        # The reader takes 4,096 bytes beyond a chunk, then more as needed.
        head = '{"in":2,"str":{"pre":0,"str":"'
        before = len(text(CONTROL[:-1]))
        for end in (CHUNK, CHUNK + 4094, CHUNK + 4095, CHUNK + 4096, CHUNK + 4097, CHUNK + 80000, 3 * CHUNK + 7):
            line = head + "x" * (end - before - len(head) - 3) + '"}}'
            self.assertEqual(before + len(line), end)
            data = text(CONTROL[:-1] + [line, CONTROL[-1]])
            for d in (data, data[:-1]):
                with self.subTest(end=end, newline=d is data):
                    self.assertEqual(self.readers(d), "readers: same")
                    self.assertEqual(self.native(d).returncode, 0)

    def test_numbers(self):
        # The fast reader takes eight digits at once.
        values = [0, 1, 9, 10, 99, 2147483647, 2147483648, 4294967295, 4294967296, 9999999999, 10000000000]
        for n in range(2, 21):
            values += [int("1234567890" * 2) // 10 ** (20 - n), 10 ** n - 1, 10 ** (n - 1), 9 * 10 ** (n - 1) + 1]
        rows = [f'{{"ie":{i},"natVal":"{v}"}}' for i, v in enumerate(values, 2)]
        for data in (text(CONTROL + rows), text(CONTROL + rows)[:-1]):
            self.assertEqual(self.readers(data), "readers: same")
        # Distinct numbers are distinct terms, so none was read as another.
        for size in range(1, 12):
            for at in range(size):
                digits = "1" * at + "2" + "1" * (size - at - 1)
                other = "1" * size
                data = text(CONTROL + [f'{{"ie":2,"natVal":"{digits}"}}', f'{{"ie":3,"natVal":"{other}"}}'])
                self.assertEqual(self.readers(data), "readers: same")

    def test_malformed_numbers(self):
        for size in (1, 2, 7, 8, 9, 10):
            for bad in (b"/", b":", b"\x00", b"\x80", b"\xb1", b"p", b"-", b"."):
                for at in {0, size // 2, size}:
                    number = b"1" * at + bad + b"1" * (size - at)
                    data = text(CONTROL) + b'{"ie":2,"sort":' + number + b"}\n"
                    with self.subTest(number=number):
                        self.assertEqual(self.native(data).returncode, 1)
        for number in ("00", "01", "0000000", "00000001", "000000001", "0123456789", ""):
            with self.subTest(number=number):
                self.check(text(CONTROL + [f'{{"ie":2,"sort":{number}}}']), 1, "malformed export")

    def test_a_wrong_proof_that_takes_long_to_compare(self):
        good = Path("tests/native/slow-rejection.ndjson").read_bytes()
        self.check(good, 0, "checked 44 declarations")
        rows = good.decode().splitlines()
        fine, same = (i for i, line in enumerate(rows) if line.startswith('{"thm":'))
        wrong = json.loads(rows.pop(fine))
        wrong["thm"]["value"] = json.loads(rows[same - 1])["thm"]["value"]
        self.check(text([*rows, json.dumps(wrong, separators=(",", ":"))]), 1, "fine: value has the wrong type")

    def test_a_guess_that_ends_inside_a_function_type(self):
        # def ignore : Type -> Type := fun _ => Prop
        # axiom witness : ignore A, where A is a long chain of function types in a `let`
        # def outer : Type := forall _ : Type, let _ : ignore Prop := witness; Prop
        # Comparing A with Prop is given up amid the chain. The sorts seen there
        # must not count for `outer`, which lives in Type 1.
        rows = [META, *(f'{{"in":{i},"str":{{"pre":0,"str":"{x}"}}}}' for i, x in ((1, "ignore"), (2, "witness"), (3, "outer"))),
                '{"il":1,"succ":0}', '{"il":2,"succ":1}']
        ids = iter(range(20000))

        def term(kind, value):
            i = next(ids)
            rows.append(json.dumps({"ie": i, kind: value}, separators=(",", ":"), sort_keys=True))
            return i

        def pi(a, b):
            return term("forallE", {"binderInfo": "default", "body": b, "name": 0, "type": a})

        prop, one, two = (term("sort", i) for i in range(3))
        rows.append(definition(1, pi(one, one), term("lam", {"binderInfo": "default", "body": prop, "name": 0, "type": one})))
        ignore, chain = term("const", {"name": 1, "us": []}), prop
        for _ in range(4900):
            chain = pi(pi(prop, prop), chain)
        chain = term("letE", {"body": chain, "name": 0, "nondep": True, "type": one, "value": prop})
        rows.append(json.dumps({"axiom": {"isUnsafe": False, "levelParams": [], "name": 2,
                                          "type": term("app", {"arg": chain, "fn": ignore})}}, separators=(",", ":")))
        let = term("letE", {"body": prop, "name": 0, "nondep": True, "type": term("app", {"arg": prop, "fn": ignore}),
                            "value": term("const", {"name": 2, "us": []})})
        outer = pi(one, let)
        self.check(text([*rows, definition(3, one, outer)]), 1, "outer: value has the wrong type")
        self.check(text([*rows, definition(3, two, outer)]), 0, "checked 3 declarations")

    def arena(self, name):
        return lzma.open(Path(__file__).parent / "arena" / f"{name}.ndjson.xz").read()

    def test_a_power_too_large_to_compute_is_not_zero(self):
        self.check(self.arena("nat-pow-huge"), 1, "natPowTwoHuge: Lean computes no numeral of this size")

    def test_arguments_that_are_dropped_in_the_end(self):
        # Only the fast kernel can do this one.
        for jobs in ("1", "8"):
            r = self.native(self.arena("discarded-argument-chain"), jobs)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_results_are_not_used_again_in_the_wrong_place(self):
        for name, ok, e in reuse.cases():
            for extra in ({}, {"BLEAN_REFERENCE": "1"}):
                with self.subTest(name, **extra):
                    r = self.native(e.data(), "1", BLEAN_NOTES="1", **extra)
                    self.assertEqual(r.returncode, 0 if ok else 1, r.stdout + r.stderr)
                    self.assertIn("has the wrong type" if not ok else "" if extra else " 0 left", r.stderr)

    def test_segmented_first_error(self):
        # The earliest mistake is in the last namespace. Enough later
        # mistakes in the first one can send the rest straight to retry.
        names = ['{"in":%d,"str":{"pre":0,"str":"G%d"}}' % (j + 1, j) for j in range(8)]
        rows = [META, *names, *ROWS[1:], '{"il":2,"succ":1}', '{"ie":2,"sort":2}']
        for i in range(8193):
            rows.append('{"in":%d,"str":{"pre":%d,"str":"x%d"}}' % (i + 9, 1 + i % 8, i))
            bad = i == 7 or (8 <= i <= 320 and i % 8 == 0)
            rows.append(definition(i + 9, 2 if bad else 0, 1))
        for jobs in ("1", "4"):
            result = self.native(text(rows), jobs)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn("G7.x7: value has the wrong type", result.stderr)

    def test_notes_are_there_when_a_check_fails(self):
        r = self.native(text(WRONG), BLEAN_NOTES="1")
        for phase in ("read in parallel", "fast kernel: 1 tasks, 1 left", "reference kernel: 1 tasks"):
            self.assertIn(phase, r.stderr)


if __name__ == "__main__":
    unittest.main()
