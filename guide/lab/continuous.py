"""A scoped experiment in a temporary, unsigned Den. No remote writes.

Inputs are produced by ferry-lean.sh and ferry-packages.sh. Recheck the
model and compare all outputs. Also exercise a deliberately bad *copy*
of one observation. The output is local teaching evidence, no authority.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import urllib.request
from capture import verified

LAB = Path(__file__).resolve().parent
ROOT = LAB.parents[1]
NAME = 'brattle_ferry'
VERSION = '0.1.0'
SCOPE = 'BLean lab / Ferry.receipt + board table only'


def sha(b):
    return hashlib.sha256(b).hexdigest()


def filehash(f):
    return sha(Path(f).read_bytes())


def read(f):
    return json.loads(Path(f).read_text())


def write(f, data):
    Path(f).write_text(json.dumps(data, indent=2, sort_keys=True) + '\n')


def run(*args, reference=False):
    env = {k: v for k, v in os.environ.items() if not k.startswith('BLEAN_')}
    if reference:
        env['BLEAN_REFERENCE'] = '1'
    p = subprocess.run(args, capture_output=True, text=True, env=env, timeout=180)
    if p.returncode != 0:
        raise RuntimeError(f'{args} exited {p.returncode}\n{p.stdout[-400:]}\n{p.stderr[-400:]}')
    return p.stdout.strip()


def check_table(table):
    lines = table.splitlines(keepends=True)
    if len(lines) != 65536:
        return f'expected 65536 rows, got {len(lines)}'
    for i, line in enumerate(lines):
        f, p = divmod(i, 256)
        want = f'true {f-p}\n' if 0 < p <= f else f'false {f}\n'
        if line != want.encode():
            return f'free={f} party={p} expected {want.strip()}, got {line[:28]!r}'
    return ''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=ROOT / 'build/ferry')
    parser.add_argument('--reprove', action='store_true',
                        help='also run Rattle on the package in the temporary Den')
    parser.add_argument('--scute', type=Path, help='local copy of the pinned archive')
    parser.add_argument('--blean', type=Path, default=Path(os.environ.get('BLEAN', ROOT / 'blean')))
    args = parser.parse_args()
    out = args.out.resolve()
    receipt = out / 'board-record.json'
    receipt.unlink(missing_ok=True)
    rat = shutil.which('rat')
    if not rat:
        raise SystemExit('Need rat 0.3.0 with den record on PATH')
    blean = args.blean.resolve()
    bin_dir = os.getenv('LEAN_BIN') or Path(run('lean', '--print-prefix')) / 'bin'
    checker = Path(bin_dir) / 'leanchecker'
    runs = {lang: verified(lang, out, bin_dir) for lang in ('lean','rattle','blood')}
    if not (out / 'lean.version').read_text().startswith('Lean (version 4.37.0,'):
        raise ValueError('Use Lean 4.37.0 for the ferry')
    graph = out / 'Ferry.ndjson'
    table = {lang: (out / (lang + '.rows')).read_bytes()
             for lang in ('lean', 'blood', 'rattle')}
    for lang, data in table.items():
        reason = check_table(data)
        if reason:
            raise ValueError(f'{lang}: {reason}')
    if len(set(table.values())) != 1:
        raise ValueError('The rows differ.')
    # Use the captures, never infer equality from either package name or version.
    scute = read(LAB.parent / 'data/rat-scute.json')
    drop = read(LAB.parent / 'data/rat-drop.json')
    release = scute['versions'][0]
    archive_hash = release['sha256']
    blood = drop['versions'][0]
    if any(s['name'] != NAME or s['versions'][0]['version'] != VERSION for s in (drop, scute)):
        raise ValueError('Unexpected package')
    locked = (out / 'client.rat.lock').read_text()
    if (f'sha256 = "{archive_hash}"' not in locked or
            f'rattle = "{release["proof"]["rattle"]}"' not in locked):
        raise ValueError('The locked scute or compiler changed. Review it before a new edition.')
    if blood['hash'] not in (out / 'client.blood.txt').read_text():
        raise ValueError('Unexpected Blood release')
    if args.scute:
        archive = args.scute.read_bytes()
    else:
        url = f'https://den.rattle.fast/pkg/{NAME}/{VERSION}.tar.gz'
        with urllib.request.urlopen(url, timeout=60) as response:
            archive = response.read(1024 * 1024)
    if sha(archive) != archive_hash:
        raise ValueError('Unexpected scute bytes')
    tag = (out / 'blood.version').read_text().strip()
    rat_tag = (out / 'rat.version').read_text().strip()
    if not tag.startswith('blood 0.0.25 ') or rat_tag != run(rat, '--version'):
        raise ValueError('Review the tools and regenerate both tables first')
    tools = {'blood_version': tag, 'rat_version': rat_tag, 'blean': filehash(blean), 'leanchecker': filehash(checker),
             'rat': filehash(rat), 'rattle': release['proof']['rattle']}
    if filehash(graph) != read(LAB.parent / 'data/ferry-export.json')['sha256']:
        raise ValueError('This edition expects the exact export of Ferry.receipt from Lean 4.37.')
    files = {f.name: filehash(f) for f in (graph, LAB / 'Ferry.lean',
             LAB / 'ferry-client.rt', LAB / 'ferry-client.blood.txt',
             LAB / 'ferry-packages.sh', LAB / 'ferry-lean.sh', LAB / 'continuous.py',
             out / 'client.rat.lock', out / 'client.blood.txt')}
    manifest = dict(scope=SCOPE, scute=archive_hash, drop=blood['hash'],
                    tools=tools, files=files, runs=runs, rows={k: sha(v) for k, v in table.items()})
    # The hash of this manifest is a reference, not independent attestation.
    key = sha(json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode())
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        den = root / 'den'
        (den / 'index').mkdir(parents=True)
        (den / 'pkg' / NAME).mkdir(parents=True)
        write(den / 'index' / (NAME + '.json'), dict(name=NAME, versions=[release]))
        (den / 'pkg' / NAME / (VERSION + '.tar.gz')).write_bytes(archive)
        run(rat, 'den', 'check', den)
        events = []
        for phase in ('baseline', 'repeat', 'damage a copy', 'restore'):
            if filehash(graph) != files[graph.name]:
                raise ValueError('The exported graph changed')
            run(checker, '--from-export', graph)
            run(blean, 'native', '-j', '2', graph)
            run(blean, 'native', '-j', '1', graph, reference=True)
            obs = table['rattle']
            if phase == 'damage a copy':
                obs = obs.replace(b'false 0\n', b'true 0\n', 1)
            reason = check_table(obs)
            if bool(reason) != (phase == 'damage a copy'):
                raise ValueError('Negative control did not distinguish the observations')
            record = dict(name=NAME, version=VERSION,
                          prover=dict(name=SCOPE, version=key),
                          at=int(time.time()), result='failed' if reason else 'proved')
            if reason:
                record['why'] = 'Deliberate table control. ' + reason
            event = root / 'event.json'
            write(event, [record])
            run(rat, 'den', 'record', den, event)
            run(rat, 'den', 'check', den)
            events.append(dict(phase=phase, observed=sha(obs), event=record))
            print(phase, record['result'], reason)
        history = read(den / 'assets/proofs.json')['packages'][NAME]
        expected = [('proved', 2), ('failed', 1), ('proved', 1)]
        summary = [(r['result'], r['runs']) for r in history]
        if summary != expected:
            raise ValueError(f"Unexpected history {summary}")
        native = None
        if args.reprove:
            command = [rat, 'den', 'reprove', '--json', den, NAME + '@' + VERSION]
            # The package prover can take longer than a replay of one theorem.
            subprocess.run(command, check=True, timeout=2100)
            run(rat, 'den', 'check', den)
            fresh = read(den / 'assets/proofs.json')['packages'][NAME]
            if len(fresh) != len(history) + 1 or fresh[:-1] != history:
                raise ValueError('Changed the history of the other prover')
            native = fresh[-1]
            if (native['result'] != 'proved' or native['version'] != VERSION or
                    native['prover']['version'] != tools['rattle']):
                raise ValueError(f'Unexpected reproof {native}')
        write(receipt, dict(experiment='Local control. Never submit to a public registry.',
                            manifest=manifest, key=key, events=events, history=history, rattle_reproof=native))
        print('temporary Den', summary)
        print('rows', len(table['lean'].splitlines()), 'accepted', table['lean'].count(b'true '))


if __name__ == '__main__':
    main()
