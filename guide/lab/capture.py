"""Keep a stale result from being mistaken for a successful rerun.

These are local run records, not attestations. Use a separate output directory
for every simultaneous run. The source text and compiler files must remain
unchanged while the client is being built and run.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

LAB = Path(__file__).resolve().parent
CLIENT = {'lean': 'Ferry.lean', 'blood': 'ferry-client.blood.txt', 'rattle': 'ferry-client.rt'}
EXTRA = {'lean': ['Ferry.ndjson', 'lean.version'], 'blood': ['client.blood.txt', 'blood.version'],
         'rattle': ['client.rat.lock', 'rat.version']}
TOOLS = {'lean': ['lean', 'leanexport', 'leanchecker'], 'blood': ['blood'], 'rattle': ['rat']}


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        while part := f.read(1 << 19):
            h.update(part)
    return h.hexdigest()


def inputs(lang, bin_dir=None):
    files = [CLIENT[lang], 'capture.py', 'ferry-lean.sh' if lang == 'lean' else 'ferry-packages.sh']
    tools = {}
    for name in TOOLS[lang]:
        path = Path(bin_dir) / name if bin_dir and lang == 'lean' else shutil.which(name)
        if not path:
            raise FileNotFoundError(name)
        tools[name] = sha(path)
    return dict(files={name: sha(LAB / name) for name in files}, tools=tools)


def outputs(lang, out):
    return {name: sha(out / name) for name in [lang + '.rows', *EXTRA[lang]]}


def verified(lang, out, bin_dir):
    receipt = json.loads((out / (lang + '.run.json')).read_text())
    have = dict(inputs=inputs(lang, bin_dir), outputs=outputs(lang, out))
    if receipt != have:
        raise ValueError(f'Sources, tools or results changed. Rebuild the {lang} client.')
    return have


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('action', choices=['begin', 'finish'])
    ap.add_argument('language', choices=CLIENT)
    ap.add_argument('out', type=Path)
    ap.add_argument('bin_dir', type=Path, nargs='?')
    args = ap.parse_args()
    lang, out = args.language, args.out
    pending, receipt = out / (lang + '.pending'), out / (lang + '.run.json')
    if args.action == 'begin':
        for path in (pending, receipt, out / 'board-record.json'):
            path.unlink(missing_ok=True)
        pending.write_text(json.dumps(inputs(lang, args.bin_dir)))
        return
    before = json.loads(pending.read_text())
    if before != inputs(lang, args.bin_dir):
        raise ValueError(f'{lang} client inputs changed during the run')
    record = dict(inputs=before, outputs=outputs(lang, out))
    pending.write_text(json.dumps(record, sort_keys=True, indent=2) + '\n')
    pending.replace(receipt)


if __name__ == '__main__':
    main()
