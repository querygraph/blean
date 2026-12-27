"""What a saved base tells you about an unsigned, temporary Den.

Reconstruct four local observations from the book. All variations below are
disposable test fixtures. Nothing writes to a registry or the input records.
"""
import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile
import urllib.request

from compare import read_record
from continuous import LAB, NAME, ROOT, VERSION, filehash, read, run, sha, write

DATA = LAB.parent / 'data'


def record(rat, den, event):
    src = den.parent / 'observation.json'
    write(src, [event])
    run(rat, 'den', 'record', den, src)


def compare_with_base(rat, old, copy):
    plain = run(rat, 'den', 'check', copy)
    p = subprocess.run([rat, 'den', 'check', copy, '--base', old],
                       capture_output=True, text=True, timeout=60)
    if p.returncode == 0 or 'was changed' not in p.stderr:
        raise ValueError(('Missing history check', p.returncode, p.stderr))
    return dict(plain=plain, with_base=p.stderr.strip(), exit=p.returncode)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--record', type=Path, default=DATA / 'board-record-dc7cb61.json')
    parser.add_argument('--out', type=Path, default=ROOT / 'build' / 'history.json')
    parser.add_argument('--scute', type=Path, help='local archive, checked against the printed release')
    args = parser.parse_args()
    rat = shutil.which('rat')
    if not rat:
        raise SystemExit('Install the pinned rat from Chapter 22')
    report = read_record(args.record)
    events = [e['event'] for e in report['events']]
    release = read(DATA/'rat-scute.json')['versions'][0]
    if args.scute:
        data = args.scute.read_bytes()
    else:
        url = f'https://den.rattle.fast/pkg/{NAME}/{VERSION}.tar.gz'
        with urllib.request.urlopen(url,timeout=60) as response:
            data = response.read(1024*1024)
    if sha(data) != release['sha256'] or sha(data) != report['manifest']['scute']:
        raise ValueError('Unexpected package archive')
    results = {}
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        old = root/'saved'
        (old/'index').mkdir(parents=True)
        (old/'pkg'/NAME).mkdir(parents=True)
        write(old/'index'/(NAME+'.json'), dict(name=NAME, versions=[release]))
        (old/'pkg'/NAME/(VERSION+'.tar.gz')).write_bytes(data)
        for e in events[:3]:
            record(rat,old,e)
        twice = root/'twice'
        shutil.copytree(old, twice)
        record(rat,twice,dict(events[2],why='Second reason in a local control.'))
        run(rat,'den','check',twice,'--base',old)
        ledger = Path('assets/proofs.json')
        summary = read(twice/ledger)['packages'][NAME]
        if len(summary)!=2 or summary[-1]['runs']!=2 or summary[-1]['why']!=events[2]['why']:
            raise ValueError('Repeated failures changed behavior')
        record(rat,old,events[-1])
        run(rat,'den','check',old)
        if read(old/ledger)['packages'][NAME] != report['history']:
            raise ValueError('Failed to reconstruct the book record')
        unchanged = root/'unchanged'
        shutil.copytree(old,unchanged)
        run(rat,'den','check',unchanged,'--base',old)
        for mode in ('omitted', 'changed result', 'changed reason'):
            current = root/mode
            shutil.copytree(old,current)
            history = read(current/ledger)
            rows = history['packages'][NAME]
            if mode == 'omitted':
                del rows[1]
            elif mode == 'changed result':
                rows[1]['result']='proved'
                rows[1].pop('why')
            else:
                rows[1]['why']='A different explanation in a local control.'
            write(current/ledger,history)
            results[mode] = compare_with_base(rat,old,current)
            print(mode, 'plain accepted, saved base refused')
    print('Two failures, one entry, first reason retained')
    args.out.parent.mkdir(exist_ok=True, parents=True)
    write(args.out,dict(archive=sha(data), record=filehash(args.record),
                        rat=run(rat,'--version'), executable=filehash(rat),
                        trials=results, repeated_failure=summary[-1], unchanged=True))


if __name__=='__main__':
    main()
