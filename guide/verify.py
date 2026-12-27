#!/usr/bin/env python3
"""Check the archived experiments and assemble the book, offline.

For fresh prover runs use the commands in Chapter 22.
"""
from collections import Counter
import csv
import hashlib
import json
import lzma
from pathlib import Path
from statistics import median
import subprocess
import sys

from lab.alter import change
from lab.compare import read_record, changes

GUIDE = Path(__file__).resolve().parent
LAB = GUIDE / 'lab'
DATA = GUIDE / 'data'
VERSIONS = ['23', '25', 'dc7cb61']
MODES = {f'{mode}-{jobs}' for mode in ('normal', 'reference') for jobs in (1, 2, 8)}


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def load(name):
    return json.loads((DATA / f'{name}.json').read_text())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check_replay():
    tick = (DATA / 'ticket.ndjson').read_bytes()
    other = change(tick)
    check([i+1 for i,(x,y) in enumerate(zip(tick, other)) if x != y] == [591], 'Ticket offset')
    check((tick[590], other[590]) == (49, 50), 'Ticket change')
    ids = {}
    for ver in VERSIONS:
        r = load(f'replay-{ver}')
        a = load(f'addition-{ver}')
        ids[ver] = r['checker_sha256']
        check(ids[ver] == a['checker_sha256'], f'{ver} binary')
        check(r['official'] == a['official'], f'{ver} Lean installations')
        for name, record in r['source'].items():
            check(record['sha256'] == sha((LAB / (name + '.lean')).read_bytes()), name)
        cases = {e['name']: e for e in r['exports']}
        check(len(cases) == len(r['exports']) == 20, f'{ver} cases')
        for name, raw in [('ticket', tick), ('changed', other)]:
            check(cases[name]['sha256'] == sha(raw), name)
        for name, case in cases.items():
            check(case['outcomes'] == dict.fromkeys(MODES | {'official'},case['expected']), name)
        eight = {(e['target'], e['replaced'], e['answer']) for e in a['exports']}
        check(len(a['exports']) == 8 and eight == {
            (tag, alt, n) for tag in ('37','38') for alt in (False,True) for n in (0,5)
        }, f'{ver} arithmetic coverage')
        for e in a['exports']:
            expected = dict.fromkeys(MODES, int(e['answer'] != (0 if e['replaced'] else 5)))
            expected['official'] = int(e['answer'] != 5)
            check(e['outcomes'] == expected, (ver, e))
        for stem, obj in [('replay',r),('addition',a)]:
            if ver != VERSIONS[0]:
                check(list(changes(load(stem+'-'+VERSIONS[0]),obj)) == ['checker_sha256'],
                      (stem,ver,'unexpected variation'))
    check(len(set(ids.values())) == len(ids), 'Reused a binary')
    print('Ticket byte 591, 140 replays and 56 arithmetic results per checker')
    return ids


def check_tables(ids):
    expected = hashlib.sha256()
    accepted = 0
    for free in range(256):
        for party in range(256):
            yes = 0 < party <= free
            left = free - party if yes else free
            expected.update(f'{str(yes).lower()} {left}\n'.encode('ascii'))
            accepted += int(yes)
    check(accepted == 32640, 'Accepted count')
    scute = load('rat-scute')['versions'][0]
    drop = load('rat-drop')['versions'][0]
    prove = load('rat-prove')
    check(prove['rattle'] == scute['proof']['rattle'], 'Compiler identity')
    check(any(p['name']=='brattle_ferry' and p['version']=='0.1.0' and p['proved']
              for p in prove['packages']), 'Missing Rattle proof')
    old = None
    for ver in VERSIONS:
        doc = read_record(DATA / f'board-record-{ver}.json')
        m = doc['manifest']
        check(m['tools']['blean'] == ids[ver], f'{ver} BLean')
        check(m['scute'] == scute['sha256'] and m['drop'] == drop['hash'], 'Registry identity')
        check(set(m['rows'].values()) == {expected.hexdigest()}, 'Ferry table changed')
        inputs = [m['files']] + [r['inputs']['files'] for r in m['runs'].values()]
        for pin in inputs:
            for name, identity in pin.items():
                if name == 'Ferry.ndjson':
                    digest = load('ferry-export')['sha256']
                else:
                    source = (LAB/name) if (LAB/name).is_file() else DATA/name
                    digest = sha(source.read_bytes())
                check(identity == digest, ('Stale input', name, ver))
        if old is not None:
            check(list(changes(old,m)) == ['tools.blean'], f'{ver} ferry assumptions')
        old = m
    print('Three languages, 65,536 ordered pairs, 32,640 boardings and one failed control per history')


def check_runs():
    results = load('local')
    check(len({r['test'] for r in results}) == len(results) == 502, 'Scored corpus')
    check(Counter(r['expected'] for r in results) == {'reject':234, 'accept':268}, 'Scored split')
    for r in results:
        check(r['verdict']==r['expected'] and r['status']=='correct' and not r['retry'], r['test'])
    history = load('arena')
    check([history[n] for n in ['scored','either','wrong']] == [502,12,0], 'Public snapshot')
    runs = load('linux')[1:]
    names = {r['name'] for r in runs}
    check(len(names)==12 and len(runs)==60, 'Linux experiment size')
    for trial in (-1,0,1,2,3):
        check(Counter(r['name'] for r in runs if r['trial']==trial)==dict.fromkeys(names,1),
              ('Incomplete round', trial))
    for r in runs:
        check(r['exit']==0 and r['jobs']==8 and r['data']=='mathlib',r['name'])
        if r['trial'] >= 0:
            check(r['input_blocks']==r['major']==0, 'Cold timed run')
    for name, value in {'pp17':8.4402, 'orl17':8.7859, 'closer18:reuse':12.0492,
                        'trial16':16.9005, 'trial16:reuse':12.3731}.items():
        wall = [r['wall'] for r in runs if r['name']==name and r['trial']>=0]
        check(abs(median(wall)-value)<0.000051, ('Median changed', name))
    print('502 scored cases, 12 warmups and four complete timing rounds')


def check_pairs(ids):
    p = load('pairs')
    check(p['columns'] == ['8f64aa0','beabaa8','dc7cb61'] and p['workers'] == [1,8], 'Pair tests')
    check(p['lean'] == {n:v['sha256'] for n,v in load('replay-23')['official'].items()}, 'Official binaries')
    check(p['inputs']['beabaa8']['sha256'] == ids['23'] and
          p['inputs']['dc7cb61']['sha256'] == ids['dc7cb61'], 'Revision binaries')
    check(len({tuple(r[:3]) for r in p['cases']}) == len(p['cases']) == 424, 'Pair cases')
    counts = Counter()
    for version, rule, mode, _, official, answers in p['cases']:
        old, source, current = answers
        check(official in (0,1) and source == current == [official]*2, (version,rule,mode))
        check(old[0] == old[1], 'Width changes answer')
        counts[version,official,old[0]] += 1
    check(counts == {('37',1,0):107, ('37',1,1):47, ('37',0,0):58,
                     ('38',0,0):188, ('38',1,1):24}, 'Equality disagreements')
    print('424 pairs with three revisions and two worker counts. All 107 old disagreements reproduced')


def check_labels():
    labels = load('labels')
    check(labels['workers'] == [1] and labels['columns'] == ['beabaa8','dc7cb61'], 'Corpus settings')
    check(labels['lojok'] == '3c1aca064ce13ec0935c4615496e4c8fbd1eb13e', 'Corpus revision')
    check(labels['inputs'] == {k:load('pairs')['inputs'][k] for k in labels['columns']}, 'BLean versions')
    check(len({r[0] for r in labels['cases']}) == len(labels['cases']) == 3318, 'Corpus cases')
    totals, official = Counter(), Counter()
    limits = 0
    for name, _, label, (source, current), lean in labels['cases']:
        totals[(label,*source)] += 1
        totals[('updated '+label,*current)] += 1
        disputed = label == 'reject' and 0 in source+current
        check(disputed == (lean is not None), ('Missing replay', name))
        if disputed:
            limits += name.startswith('limits/')
            official[tuple(sorted(lean.items()))] += 1
            if 0 in current or 0 in lean.values():
                check(name == 'v436/eta_rec_prop_written.ndjson' and current == [0,0]
                      and lean == {'4.36.0':1, '4.37.0':0}, name)
    expected = {('reject',0,0):33, ('reject',0,2):14, ('reject',1,1):2106, ('reject',2,2):281,
                ('updated reject',0,0):1, ('updated reject',1,1):2159, ('updated reject',2,2):274}
    for tag in ['accept','updated accept']:
        expected.update({(tag,n,n):value for n,value in enumerate([642,80,162])})
    check(totals == expected and limits == 36, ('Counts for Chapter 15',limits))
    check(official == {(('4.36.0',1),('4.37.0',0)):1, (('4.36.0',1),('4.37.0',1)):23,
                       (('4.38.0-rc1',1),):23}, 'Official disagreements')
    print('3,318 labelled files, 47 disputed acceptances and one version change')


def check_history():
    r = load('history')
    d = load('board-record-dc7cb61')
    check(r['record'] == sha((DATA / 'board-record-dc7cb61.json').read_bytes()), 'History input')
    check(r['executable'] == d['manifest']['tools']['rat'] and r['archive'] == d['manifest']['scute'],
          'History inputs')
    check(r['unchanged'] and set(r['trials']) == {'omitted','changed result','changed reason'},
          'Den comparisons')
    for mode,test in r['trials'].items():
        check(test['exit'] == 1 and 'was changed' in test['with_base']
              and 'The den is sound' in test['plain'], mode)
    twice = r['repeated_failure']
    first = d['history'][1]
    check(twice['runs'] == 2 and twice['why'] == first['why']
          and twice['prover'] == first['prover'] and twice['result'] == 'failed', 'Failure summary')
    print('Saved-base controls and first failure retained by rat')


def check_rank(csv_name, record, count, wall_rank, instruction_rank, pin):
    with (DATA / csv_name).open(newline='') as f:
        rows = list(csv.DictReader(f))
    check(len({row['checker'] for row in rows}) == len(rows) == count, csv_name)
    b, = [row for row in rows if row['checker'] == 'blean']
    check(b['rev'].startswith(pin), 'Arena revision')
    for field, expected, value, delta in [
        ('wall',wall_rank,record['wall_time'],0.000051),
        ('instructions.billion',instruction_rank,record['instructions']/1e9,0.00051)]:
        actual = float(b[field])
        check(abs(actual-value) <= delta and sum(float(row[field])<actual for row in rows)+1==expected,
              (csv_name,field,expected))
    print(f'{pin} Mathlib rank among {count} successful rows, wall {wall_rank}, instructions {instruction_rank}')


def check_proposals():
    doc = load('submission')
    old, new = doc['runs']
    check(doc['workers'] == 1 and doc['export']['declarations'] == 838926, 'Whole Mathlib')
    xz = GUIDE.parent / 'tests' / 'train' / 'init-start.ndjson.xz'
    check(sha(lzma.decompress(xz.read_bytes())) == doc['training']['sha256'], 'Training file')
    check((old['blood'],new['blood']) == ('0.0.23','0.0.25'), 'Blood versions')
    check(old['revision'].startswith('d2d84bb')
          and new['revision'] == load('pairs')['inputs']['dc7cb61']['revision'], 'Submission revisions')
    rows = {r.split()[0]:float(r.split()[2]) for r in (DATA/'x86.txt').read_text().splitlines()}
    for row, n in [(old,42),(new,48)]:
        check(len(row['sources']) == n, row['name'])
        check(round(row['instructions']/1e9,3) == rows['a-'+row['name']+'.x'], 'QEMU table')
        check(0 < row['main_executable'] <= row['instructions'], 'Library count')
    delta = 100*(1-new['instructions']/old['instructions'])
    check(round(delta,1) == 24.8, 'Change in Chapter 16')
    print('Two Mathlib instruction counts on a common profile input, reduction %.2f%%' % delta)


def check_inputs():
    root = GUIDE.parent
    pins = json.loads((GUIDE / 'book' / 'inputs.json').read_text())
    check(all((root/name).resolve().is_relative_to(root) and sha((root/name).read_bytes())==value
              for name, value in pins.items()), 'An input differs from the printed edition')
    used = json.loads((GUIDE / 'book' / 'build' / 'sources.json').read_text())
    for name, digest in used.items():
        if not name.startswith('guide/') or name.startswith(('guide/lab/','guide/data/')):
            check(pins.get(name)==digest, ('Unpinned listing',name))
    print(len(pins), 'pinned source, experiment and art files')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run without Python -O so the source checks are enabled.')
    ids = check_replay()
    check_tables(ids)
    check_pairs(ids)
    check_labels()
    check_history()
    check_proposals()
    check_rank('arena.csv', load('arena')['mathlib'], 32, 7, 18, '8f64aa0')
    check_runs()
    subprocess.run([sys.executable, GUIDE/'book'/'assemble.py'], check=True)
    check_inputs()
