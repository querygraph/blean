"""A disagreement outside the standard prelude. Run from the repository root.

These are artificial exports. No installed Lean files or packages are altered.
Require both pinned leancheckers. Every expected verdict is explicit.
"""
import argparse
import json
from pathlib import Path
from replay import ROOT, Export, VERSIONS, toolchain, invoke, digest


def example(base, replace, result):
    e = Export(base)
    at, row = next((i, r['def']) for i, r in enumerate(base)
                   if r.get('def', {}).get('name') == e.ids['Nat.add'])
    if replace:
        outer, inner = e.rows[at-1], e.rows[at-2]
        assert outer['ie'] == row['value']
        assert outer['lam']['body'] == inner['ie']
        assert outer['lam']['type'] == inner['lam']['type'] == e.nat
        new = dict(inner['lam'], body=e.zero)
        e.rows[at-2] = dict(inner, lam=new)
    x = e.expr(natVal='2')
    y = e.expr(natVal='3')
    rhs = e.expr(natVal=str(result))
    lhs = e.app(e.const('Nat.add'), x, y)
    e.decl('sum', e.eq(e.nat, lhs, rhs), e.refl(e.nat, rhs), 'thm')
    return e.data()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--blean', type=Path, default=ROOT / 'blean')
    ap.add_argument('--out', type=Path, default=ROOT / 'build' / 'guide-addition')
    args = ap.parse_args()
    exe, out = args.blean.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    receipt = out / 'addition.json'
    receipt.unlink(missing_ok=True)
    rows, official = [], {}
    for tag, (version, wire) in VERSIONS.items():
        base, lean = toolchain(tag)
        if not lean:
            raise FileNotFoundError(f"Install Lean {version} or set LEAN_4{tag}")
        actual = invoke([lean.with_name('lean'), '--version'], 0).stdout.decode()
        if not actual.startswith(f'Lean (version {version},'):
            raise RuntimeError(f'Expected Lean {version}, got {actual}')
        official[tag] = dict(version=version, format=wire, sha256=digest(lean.read_bytes()))
        for replace in (False, True):
            for answer in (0, 5):
                path = out / f"sum-{tag}-{'zero' if replace else 'usual'}-{answer}.ndjson"
                data = example(base, replace, answer)
                path.write_bytes(data)
                verdicts = {}
                for mode in ('normal', 'reference'):
                    for n in (1, 2, 8):
                        expect = int(answer != (0 if replace else 5))
                        env = {'BLEAN_REFERENCE': '1'} if mode == 'reference' else {}
                        p = invoke([exe, 'native', '-j', str(n), path], expect, env)
                        want = b'sum: value has the wrong type' if expect else b'checked 40 declarations'
                        if want not in p.stdout + p.stderr:
                            raise RuntimeError((path, mode, n, p.stdout, p.stderr))
                        verdicts[f'{mode}-{n}'] = p.returncode
                p = invoke([lean, '--from-export', path], int(answer != 5))
                want = b"declaration 'sum'" if p.returncode else b'accepts the solution'
                if want not in p.stdout + p.stderr:
                    raise RuntimeError((path, p.stdout, p.stderr))
                verdicts['official'] = p.returncode
                (out / (path.stem + '-official.txt')).write_bytes(p.stdout + p.stderr)
                print(path.stem, 'BLean', verdicts['normal-1'], 'Lean', p.returncode)
                rows.append(dict(target=tag, replaced=replace, answer=answer,
                                 sha256=digest(data), outcomes=verdicts))
    doc = dict(checker_sha256=digest(exe.read_bytes()), official=official, exports=rows)
    receipt.write_text(json.dumps(doc, sort_keys=True, indent=2) + '\n')


if __name__ == '__main__':
    main()
