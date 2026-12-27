"""Recheck the history of two verdicts with independently built executables.

The tests and generators come from the source edition. No repositories are
modified. Run one of 'pairs' and 'labels' at a time. Each output is written
only when all the selected comparisons have finished.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
import test_sets as sets

LOJOK = '3c1aca064ce13ec0935c4615496e4c8fbd1eb13e'
PIN = {'8f64aa0':'8f64aa04949bf2334de73f3cc0be819989272199',
       'beabaa8':'beabaa8e0a30fe6e4d785789e16dcd253630f4cd',
       'dc7cb61':'dc7cb614e4ab6fa9d36339ab6011252782ea0961'}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def invoke(*cmd, reference=False, lean=False):
    env = {k:v for k,v in os.environ.items() if not k.startswith('BLEAN_')}
    env['BLOOD_THREADS'] = '1'
    if reference:
        env['BLEAN_REFERENCE'] = '1'
    p = subprocess.run(cmd, env=env, capture_output=True, timeout=100)
    if p.returncode not in ((0,1) if lean else (0,1,2)):
        raise ValueError((cmd,p.returncode,(p.stdout+p.stderr)[-400:]))
    return p.returncode


def save(out, dataset, bins, rows, extra):
    result = dict(dataset=dataset, columns=list(bins), inputs={
        v:dict(revision=PIN[v],sha256=sha(b.read_bytes())) for v,b in bins.items()
    }, cases=rows, **extra)
    out.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile('w', dir=out.parent, delete=False) as temp:
        json.dump(result, temp, sort_keys=True, separators=(',', ':'))
        temp.write('\n')
    Path(temp.name).replace(out)


def pairs(bins, args, pool):
    files = []
    versions = {}
    with tempfile.TemporaryDirectory() as tmp:
        for tag in ('37','38'):
            raw, lean = sets.toolchain(tag)
            if not lean:
                raise FileNotFoundError('Missing Lean ' + tag)
            versions[tag] = sha(lean.read_bytes())
            for rule, mode in sets.cases():
                f = Path(tmp) / f'{tag}-{rule}-{mode}.ndjson'
                f.write_bytes(sets.make(raw,rule,mode))
                files.append((tag,rule,mode,f,lean))

        def replay(case):
            tag,rule,mode,f,lean = case
            answer = invoke(lean, '--from-export', f, lean=True)
            if answer != int(sets.rejection(tag,rule,mode) is not None):
                raise ValueError((f, 'Unexpected Lean verdict'))
            codes = [[invoke(b,'native','-j',str(n),f) for n in (1,8)] for b in bins.values()]
            return [tag,rule,mode,sha(f.read_bytes()),answer,codes]
        rows = list(pool.map(replay,files))
    for i,name in enumerate(bins):
        odd = [r for r in rows if r[5][i] != [r[4],r[4]]]
        print(name,len(rows),'differences',len(odd),
              Counter((r[0],r[4],*r[5][i]) for r in odd),'bad',sum(r[2]=='bad' for r in odd))
    save(args.out,'pairs',bins,rows,dict(lean=versions,workers=[1,8],
         fields=['lean','rule','mode','sha256','official','normal']))


def official(path):
    with path.open('rb') as f:
        version = json.loads(f.readline())['meta']['lean']['version']
    if version not in ('4.36.0','4.38.0-rc1'):
        raise ValueError((path,version))
    key = 'LEAN_436' if version == '4.36.0' else 'LEAN_438'
    root = Path(os.environ.get('ELAN_HOME',Path.home()/'.elan')) / 'toolchains'
    prefix = Path(os.environ.get(key,root / ('leanprover--lean4---v'+version)))
    checker = prefix / 'bin/leanchecker'
    results = {version: invoke(checker,'--from-export',path,lean=True)}
    if version == '4.36.0':
        other = Path(os.environ.get('LEAN_437',root/'leanprover--lean4---v4.37.0'))
        results['4.37.0'] = invoke(other/'bin/leanchecker','--from-export',path,lean=True)
    return results


def labels(bins, args, pool):
    src = args.lojok.resolve()
    actual = subprocess.check_output(['git','rev-parse','HEAD'],cwd=src,text=True).strip()
    if actual != LOJOK:
        raise ValueError('Check out '+LOJOK)
    subprocess.run(['git','diff','--exit-code','HEAD','--','tests'],cwd=src,check=True)
    root = src/'tests'
    files = sorted(root.rglob('*.ndjson'))
    if len(files)!=3318:
        raise ValueError('Unexpected test count')

    def replay(f):
        label = re.search(r'(?m)^\s*outcome\s*:\s*(\S+)',f.with_suffix('.yaml').read_text())[1]
        if label not in ('accept','reject'):
            raise ValueError((f,label))
        codes = [[invoke(b,'native','-j','1',f,reference=ref) for ref in (False,True)]
                 for b in bins.values()]
        oracle = official(f) if label=='reject' and any(c[0]==0 for c in codes) else None
        return [str(f.relative_to(root)),sha(f.read_bytes()),label,codes,oracle]

    rows = []
    for n,r in enumerate(pool.map(replay,files),1):
        rows.append(r)
        if n % 500 == 0:
            print(n, 'of', len(files), flush=True)
    for i,name in enumerate(bins):
        print(name,Counter((r[2],*r[3][i]) for r in rows),
              'Lean on unexpected acceptances',
              Counter(tuple(r[4].items()) for r in rows if r[4] and r[3][i][0]==0))
    save(args.out,'labels',bins,rows,dict(lojok=LOJOK,workers=[1],
         fields=['name','sha256','label','normal_and_reference','official_if_disputed_accept']))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('dataset',choices=['pairs','labels'])
    p.add_argument('--historical',type=Path)
    p.add_argument('--source',type=Path,required=True)
    p.add_argument('--submitted',type=Path,required=True)
    p.add_argument('--lojok',type=Path)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--jobs',type=int,choices=range(1,5),default=2)
    args = p.parse_args()
    bins = {}
    if args.dataset=='pairs':
        if not args.historical:
            p.error('pairs requires --historical')
        bins['8f64aa0'] = args.historical.resolve(strict=True)
    elif not args.lojok:
        p.error('labels requires --lojok')
    bins['beabaa8'] = args.source.resolve(strict=True)
    bins['dc7cb61'] = args.submitted.resolve(strict=True)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        (pairs if args.dataset=='pairs' else labels)(bins,args,pool)


if __name__=='__main__':
    main()
