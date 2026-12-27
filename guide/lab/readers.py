"""Exercise two valid JSON spellings, a control and a missing digit."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

LAB = Path(__file__).resolve().parent
ROOT = LAB.parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from test_native import CONTROL, SWAPPED, WRONG, text
from test_sets import toolchain


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--blean', default=os.getenv('BLEAN', ROOT / 'blean'), type=Path)
    parser.add_argument('--official', action='store_true')
    parser.add_argument('--out', type=Path, default=ROOT / 'build' / 'readers')
    args = parser.parse_args()
    exe = args.blean.resolve()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    clean = {k: v for k, v in os.environ.items() if not k.startswith("BLEAN_")}
    for stem, status in [('Proofs', 0), ('Data', 1), ('Last', 0)]:
        path = LAB / (stem + '.lean')
        p = subprocess.run([exe, 'native', path], capture_output=True, env=clean, timeout=45)
        if p.returncode != status:
            raise RuntimeError((stem, p.stderr))
        if args.official:
            c = toolchain('37')[1]
            if not c:
                raise FileNotFoundError('missing Lean 4.37.0')
            p = subprocess.run([c.with_name('lean'), path], capture_output=True, env=clean, timeout=45)
            if p.returncode != status:
                raise RuntimeError((stem, p.stdout, p.stderr))
        print(stem, 'accept' if not status else 'reject')
    # Only the strict reader owns unusual layouts. A missing integer must
    # never turn into zero, even inside a plausible-looking binder.
    valid = (LAB.parent / 'data' / 'ticket.ndjson').read_bytes()
    missing = valid.replace(b'"body":1,', b'"body":,', 1)
    if missing == valid:
        raise ValueError('No body found')
    for name, data, want in [('control', text(CONTROL), 0),
                             ('wrong', text(WRONG), 1),
                             ('swapped', text(SWAPPED), 1),
                             ('missing', missing, 1)]:
        path = out / (name + '.ndjson')
        path.write_bytes(data)
        if args.official and name != 'missing':
            c = toolchain('38')[1]
            if not c:
                raise FileNotFoundError('missing Lean 4.38.0-rc1')
            p = subprocess.run([c, '--from-export', path], capture_output=True, timeout=45)
            if p.returncode != want or (want and b'basicDef' not in p.stderr + p.stdout):
                raise RuntimeError((name, p.stderr, p.stdout))
        for ref in (False, True):
            env = dict(clean, BLOOD_THREADS='2', BLEAN_NOTES='1')
            if ref:
                env['BLEAN_REFERENCE'] = '1'
            for workers in (1, 8):
                p = subprocess.run([exe, 'native', '-j', str(workers), path],
                                   capture_output=True, env=env, timeout=45)
                if p.returncode != want:
                    raise RuntimeError((name, ref, workers, p.returncode, p.stderr))
                if name in ('swapped', 'wrong') and b'basicDef: value has the wrong type' not in p.stderr:
                    raise RuntimeError(p.stderr)
        print(name, 'accept' if not want else 'reject')


if __name__ == '__main__':
    main()
