"""Change valid exports and compare the fast kernel with the reference.

Three kinds of trial, in equal numbers unless --kind says otherwise:

  corrupt  Change a few references. The two kernels must agree.
  layout   Rewrite records without changing what they mean: other key orders,
           spaces and, in 3.1, ids with gaps. Keep the original verdict.
           Half of these are also corrupted, and a few repeat an id or refer
           forward, which must not be accepted.
  text     Remove, double or replace a byte, a number or a word, or a line. The
           two readers must agree, so nothing is accepted that the strict one
           refuses.

With --lean COMMAND, stock Lean checks each input too, and must accept
whatever BLean accepts. Its version must match the exports. These runs leave the ids
consecutive except in tests of malformed input.

Exit code: 0 if every trial finished and agreed, 1 for a disagreement or a
crash, 2 if nothing disagreed but some trials did not finish.
"""
import argparse, collections, concurrent.futures, glob, json, os, random, re, shlex, shutil, subprocess, sys, tempfile

REF = re.compile(rb'"(fn|arg|type|body|value|struct|name|idx|bvar|sort|param|succ)":(\d+)')
MODES = ("BLEAN_DIGESTS", "BLEAN_REFERENCE", "BLEAN_NOTES", "BLEAN_COMPARE_READERS")


def corrupt(lines, rng):
    lines = list(lines)
    terms = [i for i, l in enumerate(lines) if b'"ie":' in l]
    decls = [i for i, l in enumerate(lines) if l.startswith((b'{"def"', b'{"thm"', b'{"axiom"', b'{"opaque"', b'{"inductive"'))]
    for _ in range(rng.choice((1, 1, 1, 2, 3))):
        pool = decls if decls and (not terms or rng.random() < 0.25) else terms
        if not pool:
            break
        i = rng.choice(pool)
        spots = list(REF.finditer(lines[i]))
        if not spots:
            continue
        m = rng.choice(spots)
        old = int(m.group(2))
        near = rng.random() < 0.6
        new = max(0, old + rng.choice((-3, -2, -1, 1, 2, 3))) if near else rng.randrange(old + 1)
        lines[i] = lines[i][:m.start(2)] + str(new).encode() + lines[i][m.end(2):]
    return lines


def shuffled(x, rng):
    if isinstance(x, dict):
        items = [(k, shuffled(v, rng)) for k, v in x.items()]
        rng.shuffle(items)
        return dict(items)
    return [shuffled(v, rng) for v in x] if isinstance(x, list) else x


# Which numbers are ids, by record and field: n(ame), l(evel), e(xpression).
FIELDS = {
    "str": {"pre": "n"}, "num": {"pre": "n"}, "succ": "l", "max": "l", "imax": "l", "param": "n", "sort": "l",
    "app": {"fn": "e", "arg": "e"}, "const": {"name": "n", "us": "l"},
    "lam": {"name": "n", "type": "e", "body": "e"}, "forallE": {"name": "n", "type": "e", "body": "e"},
    "letE": {"name": "n", "type": "e", "value": "e", "body": "e"}, "proj": {"typeName": "n", "struct": "e"},
}
DECL = {"name": "n", "levelParams": "n", "type": "e", "value": "e", "all": "n", "ctors": "n", "induct": "n", "ctor": "n", "rhs": "e"}


def renumber(row, maps):
    def ids(kind, v):
        return [ids(kind, x) for x in v] if isinstance(v, list) else maps[kind](v)

    def record(v, fields):
        return {k: ids(fields[k], x) if k in fields else x for k, x in v.items()}

    out = {}
    for k, v in row.items():
        if k in ("in", "il", "ie"):
            out[k] = maps[k[1]](v)
        elif k in FIELDS:
            out[k] = record(v, FIELDS[k]) if isinstance(FIELDS[k], dict) else ids(FIELDS[k], v)
        elif k in ("def", "thm", "opaque", "axiom", "quot"):
            out[k] = record(v, DECL)
        elif k == "inductive":
            out[k] = {"types": [record(t, DECL) for t in v["types"]], "ctors": [record(t, DECL) for t in v["ctors"]],
                      "recs": [dict(record(t, DECL), rules=[record(r, DECL) for r in t["rules"]]) for t in v["recs"]]}
        else:
            out[k] = v
    return out


def ordered(x):
    """Keys in the order lean4export writes them, which is alphabetical."""
    if isinstance(x, dict):
        return {k: ordered(x[k]) for k in sorted(x)}
    return [ordered(v) for v in x] if isinstance(x, list) else x


def layout(lines, rng, gaps=True):
    """The same export, written differently."""
    rows = [ordered(json.loads(l)) for l in lines if l.strip()]
    if gaps and rows[0]["meta"]["format"]["version"] == "3.1.0" and rng.random() < 0.3:
        step = {k: rng.choice((1, 2, 3, 5000)) for k in "nle"}
        rows = [renumber(r, {k: (lambda x, s=step[k]: x * s) for k in "nle"}) for r in rows]
    # The first declarations of an export are an export too. This way any
    # record can be the last of its kind, where a reader may lose track.
    ends = [i for i, r in enumerate(rows) if not {"in", "il", "ie", "meta"} & r.keys()]
    if ends and rng.random() < 0.7:
        rows = rows[:rng.choice(ends) + 1]
    # Few odd records leave most of the file regular, and so to the fast reader.
    n = len(rows)
    odd = rng.choice(("all", "some", "few", "last", "last"))
    if odd == "last":
        kind = rng.choice(("in", "il", "ie", "ie", "ie"))
        chosen = {max((i for i, r in enumerate(rows) if kind in r), default=n - 1)}
    else:
        chosen = {i for i in range(n) if rng.random() < {"all": 1, "some": 0.1, "few": 3 / n}[odd]}
    out = []
    for i, r in enumerate(rows):
        gap = (",", ":")
        if i in chosen:
            r = shuffled(r, rng)
            gap = rng.choice(((",", ":"), (", ", ": "), (" ,\t", " : ")))
        out.append(json.dumps(r, separators=gap, ensure_ascii=i in chosen and rng.random() < 0.5).encode())
    return out


def broken_ids(lines, rng):
    """Repeat an id, or use one before it is defined. In 3.2 a gap is an error too."""
    if json.loads(lines[0])["meta"]["format"]["version"] == "3.2.0" and rng.random() < 0.25:
        # Insert an unused term so the gap is the only reason to reject it.
        lines.insert(1, b'{"ie":1,"sort":0}')
        return lines
    rows = [i for i, l in enumerate(lines) if re.search(rb'"i[nel]" ?:', l)]
    if len(rows) < 2:
        return None
    i = rng.choice(rows)
    if rng.random() < 0.5:
        lines.insert(i + 1, lines[i])
        return lines
    row = json.loads(lines[i])
    if "app" not in row:
        return None
    row["app"][rng.choice(("fn", "arg"))] = row["ie"] + rng.choice((0, 1, 7))
    lines[i] = json.dumps(row, separators=(",", ":")).encode()
    return lines


def scribble(lines, rng):
    """One change to the text, wherever it may be."""
    lines = list(lines)
    i = rng.choice([i for i, l in enumerate(lines) if l])
    l = lines[i]
    if rng.random() < 0.1:
        lines[i:i + 1] = rng.choice(([], [l, l], [l + b"".join(lines[i + 1:i + 2])], [l, b""], [l[:rng.randrange(len(l))]]))
        return lines
    pattern = rng.choice((rb".", rb"\d+", rb"\d+", rb'\w+|[^\w]', rb'"\w+":'))
    spots = [m.span() for m in re.finditer(pattern, l, re.S)] or [(0, 1)]
    x, y = rng.choice(spots)
    other = bytes([rng.choice(b'0123456789"{}[]:,. -+eE\\\t\0\xff')])
    new = rng.choice((b"", b"", l[x:y] * 2, other, l[x:y] + other, other + l[x:y]))
    lines[i] = l[:x] + new + l[y:]
    return lines


def run(command, seconds, **extra):
    env = {k: v for k, v in os.environ.items() if k not in MODES}
    env.update(extra)
    try:
        r = subprocess.run(command, capture_output=True, timeout=seconds, env=env)
    except subprocess.TimeoutExpired:
        return "timeout", ""
    code = r.returncode if r.returncode in (0, 1, 2) else f"crash {r.returncode}"
    return code, (r.stdout + r.stderr).decode(errors="replace")


def trial(job):
    a, source, seed, kind = job
    rng = random.Random(seed)
    with open(source, "rb") as f:
        lines = f.read().split(b"\n")
    want, what = None, kind
    if kind == "layout":
        broken = rng.random() < 0.1 and broken_ids(list(lines), rng)
        if broken:
            new, want, what = broken, "not accepted", "bad ids"
        elif rng.random() < 0.5:
            new, what = layout(corrupt(lines, rng), rng, not a.lean), "both"
        else:
            new, want = layout(lines, rng, not a.lean), 0
    elif kind == "text":
        new = scribble(lines, rng)
    else:
        new = corrupt(lines, rng)
    if new == lines:
        return dict(source=source, seed=seed, kind=what, result="unchanged")
    with tempfile.NamedTemporaryFile(suffix=".ndjson", delete=False) as f:
        f.write(b"\n".join(new))
    path = f.name
    x, text = run([a.binary, "native", "-j", "2", path], a.timeout, BLEAN_NOTES="1")
    y, _ = run([a.binary, "native", "-j", "2", path], a.timeout, BLEAN_REFERENCE="1")
    z = None
    if a.lean:
        z, _ = run([*shlex.split(a.lean), path], a.timeout * 3)
    codes = [c for c in (x, y, z) if c is not None]
    apart = False
    if kind == "text":
        c, said = run([a.binary, "native", "-j", "2", path], a.timeout, BLEAN_COMPARE_READERS="1")
        apart = "different" in said or x == 0 and c != 0
        codes.append(c)
    # Declining is always allowed. A verdict must be the right one.
    wrong = apart or any(str(c).startswith("crash") for c in codes)
    wrong |= {x, y} == {0, 1} or (x == 0 and z not in (0, None, "timeout"))
    wrong |= want == 0 and 1 in (x, y) or want == "not accepted" and 0 in (x, y)
    if wrong:
        result = "disagree"
    elif "timeout" in codes:
        result = "unfinished"
    elif x == 0:
        reader = "fast reader" if "read in parallel" in text else "strict reader"
        result = f"accepted, {reader}, " + ("fast kernel" if " 0 left" in text else "with the reference")
    else:
        result = {1: "rejected", 2: "declined"}[x]
    if (wrong or result == "unfinished") and a.keep:
        os.makedirs(a.keep, exist_ok=True)
        shutil.move(path, os.path.join(a.keep, f"{seed}-{os.path.basename(source)}"))
    else:
        os.unlink(path)
    return dict(source=source, seed=seed, kind=what, result=result, codes=codes)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--binary", required=True)
    p.add_argument("--trials", type=int, default=3000)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--jobs", type=int, default=6)
    p.add_argument("--timeout", type=float, default=20)
    p.add_argument("--max-bytes", type=int, default=400_000)
    p.add_argument("--kind", choices=("corrupt", "layout", "text", "all"), default="all")
    p.add_argument("--lean", help="command that checks an export with stock Lean")
    p.add_argument("--match", default="", help="only exports whose first line contains this")
    p.add_argument("--keep", help="directory for inputs that disagree or do not finish")
    p.add_argument("roots", nargs="+", help="directories of valid exports")
    a = p.parse_args()
    files = sorted(f for r in a.roots for f in glob.glob(r + "/**/*.ndjson", recursive=True) if os.path.getsize(f) <= a.max_bytes)
    # Layout trials expect acceptance, so the originals must be accepted.
    good, skipped = [], 0
    for f in files:
        with open(f, "rb") as g:
            if a.match.encode() not in g.readline():
                continue
        if run([a.binary, "native", "-j", "2", f], a.timeout)[0] == 0:
            good.append(f)
        else:
            skipped += 1
    if not good:
        sys.exit("no accepted exports. `make corpus` prepares build/current")
    rng = random.Random(a.seed)
    kinds = ("corrupt", "layout", "text") if a.kind == "all" else (a.kind,)
    jobs = [(a, rng.choice(good), a.seed * 1_000_000 + i, kinds[i % len(kinds)]) for i in range(a.trials)]
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
        done = list(pool.map(trial, jobs))
    print(f"{len(good)} exports ({skipped} not accepted and left out), {a.trials} trials, seed {a.seed}")
    for (kind, result), n in sorted(collections.Counter((d["kind"], d["result"]) for d in done).items()):
        print(f"  {kind:8} {result:45} {n}")
    bad = [d for d in done if d["result"] == "disagree"]
    slow = [d for d in done if d["result"] == "unfinished"]
    for d in (bad + slow)[:20]:
        print(d["result"], d["kind"], d["source"], d["seed"], *d["codes"])
    sys.exit(1 if bad else 2 if slow else 0)


if __name__ == "__main__":
    main()
