"""Prepare all editions from numbered chapters and versioned source material."""
from pathlib import Path
import hashlib
import json
import re
import sys
import subprocess

HERE = Path(__file__).resolve().parent
GUIDE, ROOT = HERE.parent, HERE.parents[1]
DEST = HERE / 'build'
DATA = GUIDE / 'data'
CHAPTERS = sorted(GUIDE.glob('[0-9][0-9]-*.md'))
files = {}


def checked(p):
    p = p.resolve()
    assert p.is_relative_to(ROOT), p
    b = p.read_bytes()
    files[str(p.relative_to(ROOT))] = hashlib.sha256(b).hexdigest()
    return b.decode()


def selection(lines, spec):
    result = []
    for token in spec.split(','):
        bounds = [int(v) for v in token.split('-')]
        a, b = bounds[0], bounds[-1]
        assert 1 <= a <= b <= len(lines), (a, b, len(lines))
        result.extend(lines[a-1:b])
    return result


def include(m):
    base, name, language, spec = m.groups()
    lines = checked((ROOT if base == 'root' else GUIDE) / name).splitlines()
    if spec:
        lines = selection(lines, spec)
    if language == 'prose':
        return '\n'.join(lines)
    return '\n'.join(['```' + language, *lines, '```'])


def main():
    assert CHAPTERS and [int(p.name[:2]) for p in CHAPTERS] == list(range(1,len(CHAPTERS)+1))
    subprocess.run([sys.executable, HERE / "figures.py", "--check"], check=True)
    for rel in json.loads(checked(HERE / 'figures/digests.json')):
        p = GUIDE / rel
        files[str(p.relative_to(ROOT))] = hashlib.sha256(p.read_bytes()).hexdigest()
    chapters = []
    titles = []
    for p in CHAPTERS:
        body = checked(p).strip()
        assert len(re.findall('^# ', body, re.M)) == 1, p
        title = body.splitlines()[0]
        assert title.startswith('# ' + str(int(p.name[:2])) + '. '), title
        titles.append(title[2:])
        text = re.sub(r'^@@(source|root|excerpt) (\S+) (\S+)(?: ([0-9,-]+))?$',
                      include, body, flags=re.M)
        assert '@@' not in text and text.count('```') % 2 == 0, p
        assert 'chiefscientist.com' not in text, p
        chapters.append(text)
    assert len(titles) == len(set(titles))
    book = '\n\n'.join(chapters) + '\n'
    DEST.mkdir(parents=True, exist_ok=True)
    (DEST / 'blean.md').write_text(book)
    (DEST / 'contents.txt').write_text('\n'.join(titles) + '\n')
    (DEST / 'sources.json').write_text(json.dumps(files, sort_keys=True, indent=2) + '\n')
    print(f'{len(CHAPTERS)} chapters, {len(book.split())} words, {len(files)} source files')


if __name__ == '__main__':
    main()
