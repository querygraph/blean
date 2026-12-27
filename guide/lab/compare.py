"""Compare two local ferry experiments. This checks consistency, not authorship."""
import argparse
import hashlib
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / 'data'


def require(value, message):
    if not value:
        raise ValueError(message)


def read_record(path):
    doc = json.loads(path.read_text())
    man = doc['manifest']
    encoded = json.dumps(man, sort_keys=True, separators=(',', ':')).encode()
    key = hashlib.sha256(encoded).hexdigest()
    require(doc['key'] == key, f'{path} has a stale manifest reference')
    require(set(man['rows']) == {'blood', 'rattle', 'lean'}, 'Missing language')
    require(len(set(man['rows'].values())) == 1, 'Disagreement in the tables')
    for lang, sha in man['rows'].items():
        run = man['runs'][lang]
        require(run['outputs'][lang + '.rows'] == sha, f'{lang} output mismatch')
        for name, digest in run['inputs']['files'].items():
            if name in man['files']:
                require(man['files'][name] == digest, f'{name} changed during run')
    require(man['files']['Ferry.ndjson'] == man['runs']['lean']['outputs']['Ferry.ndjson'],
            'The Lean export differs between records')
    require(len(doc['events']) == 4, 'Missing a turn')
    expected = ['proved', 'proved', 'failed', 'proved']
    for i, row in enumerate(doc['events']):
        event = row['event']
        require(event['result'] == expected[i], f'Unexpected turn {i+1}')
        require(event['prover'] == dict(name=man['scope'], version=key), 'Wrong subject')
        require((row['observed'] == man['rows']['rattle']) == (i != 2), 'Wrong control')
        require(event['name'] == 'brattle_ferry' and event['version'] == '0.1.0', 'Wrong package')
    groups = [(r['result'], r['runs']) for r in doc['history']]
    require(groups == [('proved', 2), ('failed', 1), ('proved', 1)], 'History changed')
    for item, (start, end) in zip(doc['history'], [(0, 1), (2, 2), (3, 3)]):
        event = doc['events'][start]['event']
        require(item['prover'] == event['prover'] and item['version'] == event['version']
                and item['first'] == event['at'] and item['last'] == doc['events'][end]['event']['at']
                and item.get('why', '') == event.get('why', ''), 'History and turns disagree')
    extra = doc.get('rattle_reproof')
    if extra is not None:
        require(extra['result'] == 'proved' and extra['version'] == '0.1.0'
                and extra['prover'] == dict(name='Rattle', version=man['tools']['rattle']),
                'Unexpected Rattle reproof')
    return doc


def changes(old, new, prefix=''):
    if isinstance(old, dict) and isinstance(new, dict):
        for key in sorted(set(old) | set(new)):
            name = prefix + '.' + key if prefix else key
            if key not in old or key not in new:
                yield name
            else:
                yield from changes(old[key], new[key], name)
    elif old != new:
        yield prefix


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before', type=Path, nargs='?', default=DATA/'board-record-23.json')
    parser.add_argument('after', type=Path, nargs='?', default=DATA/'board-record-25.json')
    parser.add_argument('--checker-only', action='store_true',
                        help='require a different BLean executable and otherwise identical manifests')
    args = parser.parse_args()
    a, b = (read_record(path) for path in (args.before, args.after))
    delta = list(changes(a['manifest'], b['manifest']))
    for label, record in [('before', a), ('after', b)]:
        extra = record.get('rattle_reproof')
        print(label, record['key'][:12], 'separate Rattle reproof',
              extra['result'] if extra else 'not requested')
    print('changed in the lab manifest', ', '.join(delta) or 'nothing')
    if args.checker_only:
        require(delta == ['tools.blean'], 'This is not an isolated checker change')


if __name__ == '__main__':
    main()
