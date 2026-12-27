"""Build the small examples and verify both good and bad outcomes.

Run at the root of querygraph/blean with --official for both leancheckers.
The standard library and the tests in this checkout supply the generators.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from alter import change

LAB = Path(__file__).resolve().parent
ROOT = LAB.parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from test_sets import Export, make, toolchain, VERSIONS
from test_domains import cases as domains
from test_nested import export as nested


def invoke(args, expect, extra=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith('BLEAN_')}
    env.update(BLOOD_THREADS="2")
    env.update(extra or {})
    p = subprocess.run(args, env=env, capture_output=True, timeout=90)
    if p.returncode != expect:
        raise RuntimeError(f"{args}, expected exit {expect}, got {p.returncode}\n"
                           + (p.stdout + p.stderr).decode(errors='replace')[-900:])
    return p


def probe(base, name):
    e = Export(base)
    _, typ, value = domains(e)[name]
    e.decl('probe', typ, value, 'def')
    return e.data()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--blean', type=Path, default=Path(os.getenv('BLEAN', ROOT / 'blean')))
    ap.add_argument('--out', type=Path, default=ROOT / 'build' / 'guide-tests')
    ap.add_argument('--official', action='store_true',
                    help='require the 4.37.0 and 4.38.0-rc1 leancheckers')
    args = ap.parse_args()
    exe = args.blean.resolve()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    # A failed rerun must never leave a green receipt behind.
    receipt = out / 'replay.json'
    receipt.unlink(missing_ok=True)
    matrix = []
    tools = {}
    fixtures = {}
    for tag, (version, wire) in VERSIONS.items():
        base, checker = toolchain(tag)
        if args.official:
            if not checker:
                raise FileNotFoundError(f"Install Lean {version} or set LEAN_4{tag}")
            actual = invoke([checker.with_name("lean"), '--version'], 0).stdout.decode()
            if not actual.startswith(f'Lean (version {version},'):
                raise RuntimeError(f'Expected Lean {version}, found {actual}')
            tools[tag] = {'version': version, 'format': wire,
                          'sha256': digest(checker.read_bytes())}
        fixtures[tag] = base, checker

    def test(name, data, expect, tag='37', failure=''):
        path = out / (name + '.ndjson')
        path.write_bytes(data)
        results = {}
        for mode in ('normal', 'reference'):
            env = {'BLEAN_NOTES': '1'}
            if mode == 'reference':
                env['BLEAN_REFERENCE'] = '1'
            for width in (1, 2, 8):
                p = invoke([exe, 'native', '-j', str(width), path], expect, env)
                if expect == 0 and b'checked ' not in p.stdout:
                    raise RuntimeError(f"missing success message for {name}")
                if failure and ('blean: ' + failure + ':').encode() not in p.stderr:
                    raise RuntimeError(f"unexpected failure for {name}: {p.stderr[-420:]}")
                log = out / f'{name}-{mode}-{width}.txt'
                log.write_bytes(p.stdout + p.stderr)
                results[f'{mode}-{width}'] = p.returncode
        if args.official:
            p = invoke([fixtures[tag][1], '--from-export', path], expect)
            if failure and (f"declaration '{failure}'").encode() not in p.stdout + p.stderr:
                raise RuntimeError(f"wrong Lean diagnostic in {name}: {(p.stdout+p.stderr)[-420:]}")
            (out / (name + '-official.txt')).write_bytes(p.stdout + p.stderr)
            results['official'] = p.returncode
        print(name, 'accept' if not expect else 'reject ' + failure)
        matrix.append(dict(name=name, target=tag, sha256=digest(data),
                           expected=expect, failure=failure, outcomes=results))

    source = {}
    for stem in ('Ticket', 'Passage', 'Granted', 'WrongTicket'):
        path = LAB / (stem + '.lean')
        want = int(stem == 'WrongTicket')
        p = invoke([exe, 'native', path], want)
        exported = invoke([exe, 'export', path], want)
        source[stem] = dict(sha256=digest(path.read_bytes()), status=p.returncode)
        if want:
            if exported.stdout or b'ticket:' not in p.stderr:
                raise RuntimeError('a bad source must not produce an export')
        else:
            test(stem.lower(), exported.stdout, 0)
            if stem == 'Ticket':
                wrong = change(exported.stdout)
                print('changed byte', next(i for i, (a, b) in
                      enumerate(zip(exported.stdout, wrong), 1) if a != b))
                test('changed', wrong, 1, failure='ticket')

    # Each row's expected verdict is stated independently of test_sets.rejection.
    for tag in ('37', '38'):
        base = fixtures[tag][0]
        for mode in ('chain-prefix', 'chain', 'bridge', 'bad'):
            bad = mode == 'bad' or (mode == 'chain' and tag == '37')
            test('eq-' + tag + '-' + mode, make(base, 'direct', mode),
                 int(bad), tag, 'target' if bad else '')
        test('pick-' + tag, probe(base, 'value is the type'), 0, tag)
        test('dropped-' + tag, probe(base, 'wrong argument that is dropped'),
             1, tag, 'probe')
    for length in (16, 4096):
        for valid in (True, False):
            name = f'outer-{length}-' + ('right' if valid else 'wrong')
            test(name, nested(length, 0, 1, 'tail', valid), int(not valid),
                 '38', '' if valid else 'outer')

    doc = dict(checker_sha256=digest(exe.read_bytes()), official=tools,
               source=source, exports=matrix)
    receipt.write_text(json.dumps(doc, indent=2, sort_keys=True) + '\n')
    print(len(matrix), 'exports;', sum(len(c['outcomes']) for c in matrix), 'replays')


if __name__ == '__main__':
    main()
