"""Original diagrams for the BLean book. Use Python 3 and rsvg-convert.

Ship the PNGs so print, web and EPUB readers see the same type and colours.
Only editing a figure or a data source requires the rendering tool.
"""
from pathlib import Path
from statistics import median
from html import escape
from hashlib import sha256
import json
import subprocess
import sys

HERE = Path(__file__).resolve().parent
DEST = HERE / 'figures'
DATA = HERE.parent / 'data'
SVG = HERE / 'build' / 'figures'
NAVY, INK = '#06314a', '#152d3b'
RED, ROSE = '#942d20', '#fae3d6'
TEAL, COOL = '#086558', '#d8ece6'
GOLD, CREAM, SAND = '#e9a534', '#faf8f1', '#f4e7c4'
MUTED, EDGE = '#52616b', '#d4c8af'
WHITE = '#ffffff'
W = 1080
sources = set()
outputs = []


def data(name):
    p = DATA / name
    sources.add(p)
    return json.loads(p.read_text())


def text(x, y, value, size=30, color=INK, weight=400, anchor='start', mono=False):
    family = 'Menlo,DejaVu Sans Mono,monospace' if mono else 'Helvetica Neue,DejaVu Sans,sans-serif'
    add(f'<text x="{x}" y="{y}" font-family="{family}" text-anchor="{anchor}" '
        f'font-weight="{weight}" fill="{color}" font-size="{size}">{escape(str(value))}</text>')


def mid(x, y, value, size=30, color=INK, weight=400, mono=False):
    text(x, y, value, size, color, weight, 'middle', mono)


def box(x, y, w, h, fill, r=0, stroke='none', sw=1):
    add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" '
        f'stroke="{stroke}" stroke-width="{sw}"/>')


def dot(x, y, r, fill, stroke='none', sw=1):
    add(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')


def line(x, y, u, v, color=EDGE, sw=2):
    add(f'<path d="M{x} {y} L{u} {v}" stroke="{color}" stroke-width="{sw}" fill="none"/>')


def arrow(x, y, u, color=MUTED):
    line(x, y, u-14, y, color, 3.5)
    add(f'<path d="M{u-15} {y-8} L{u} {y} L{u-15} {y+8} Z" fill="{color}"/>')


def label(x, y, value):
    text(x, y, value.upper(), 24, NAVY, 700)


def canvas(height):
    global pieces, add
    pieces = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{height}" '
              f'viewBox="0 0 {W} {height}">']
    add = pieces.append
    box(0, 0, W, height, CREAM)
    box(0, 0, W, 5, GOLD)


def render(name):
    code = '\n'.join(pieces + ['</svg>\n'])
    path = SVG / (name + '.svg')
    path.write_text(code)
    image = DEST / (name + '.png')
    subprocess.run(['rsvg-convert', '-z', '2', '-o', image, path], check=True)
    outputs.append(image)


def ticket():
    path = DATA / 'ticket.ndjson'
    sources.add(path)
    raw = path.read_bytes()
    assert len(raw) == 880 and raw[590:591] == b'1'
    terms = {}
    for row in raw.splitlines():
        r = json.loads(row)
        if 'ie' in r:
            terms[r['ie']] = r
    assert terms[7]['lam']['body'] == 1
    canvas(345)
    for x, name in [(40, 'byte 591'), (245, 'expression'), (485, 'distance'), (721, 'binder and meaning')]:
        label(x, 52, name)
    line(40, 75, 1040, 75)
    for i in (1, 2):
        good = i == 1
        color, pale = (TEAL, COOL) if good else (RED, ROSE)
        y = 146 + 119*(i-1)
        dot(93, y, 41, color)
        mid(93, y+14, i, 41, WHITE, 700, True)
        arrow(155, y, 224, color)
        text(246, y+11, f'ie {i}', 36, INK, 600, mono=True)
        arrow(372, y, 465, color)
        distance = terms[i]['bvar']
        text(485, y+11, f'bvar {distance}', 35, INK, 600, mono=True)
        arrow(628, y, 700, color)
        box(721, y-50, 319, 98, pale, 7)
        text(743, y+12, 'p' if good else 'P', 43, color, 700, mono=True)
        text(795, y+10, 'proof of P' if good else 'proposition P', 31, color, 600)
    render('ticket')


def levels():
    canvas(393)
    label(36, 52, 'operation')
    label(416, 52, 'levels waiting on the worker')
    line(36, 74, 1044, 74)
    for i, title in enumerate(['Enter the outer arrow', 'Enter an inner chain', 'Abandon it incorrectly', 'Restore and resume']):
        y = 115 + 75*i
        text(36, y+10, title, 30, INK, 500)
        box(416, y-28, 143, 57, NAVY, 5)
        mid(487, y+10, 'outer', 29, WHITE, 600, True)
        if i in (1, 2):
            for j in range(3):
                x = 567 + 151*j
                box(x, y-28, 143, 57, SAND if i == 1 else ROSE, 5,
                    RED if i == 2 and j == 2 else 'none', 3)
                mid(x+71, y+10, 'inner', 29, RED if i == 2 else INK, 600, True)
        if i == 3:
            arrow(584, y, 665, TEAL)
            text(687, y+10, 'read the outer level', 30, TEAL, 700)
    render('levels')


def slots():
    canvas(398)
    label(35, 50, 'root mask')
    for ix in range(3):
        mid(500 + 212*ix, 50, f'SLOT {ix}', 24, NAVY, 700)
    line(35, 76, 1045, 76)
    colors = [RED, TEAL, '#245481']
    for r, bits in enumerate([[59,60,61], [58,61,62]]):
        y = 161 + 146*r
        text(39, y+3, 'L' if r == 0 else 'R', 47, NAVY, 700)
        text(102, y-10, 'Reads', 28, MUTED, 500)
        text(102, y+32, ['green, blue','red, blue'][r], 31, INK, 600)
        for j, value in enumerate(bits):
            x = 500 + 212*j
            live = (r == 0) != (j == 0) or j == 2
            box(x-96, y-58, 192, 118, colors[j] if live else WHITE, 6, colors[j], 2)
            mid(x, y-7, value, 35, WHITE if live else colors[j], 700, True)
            mid(x, y+34, (['red','green','blue'][j] if live else 'unused'), 28,
                WHITE if live else MUTED, 500)
    render('slots')


def segments():
    canvas(405)
    label(37, 51, 'file order')
    names = ['Lake.arrive','Hill.start','Lake.boat.leave','Hill.finish','Lake.boat.board']
    for i, name in enumerate(names):
        c = NAVY if i % 2 == 0 else TEAL
        x = 124 + 208*i
        dot(x, 114, 33, c)
        mid(x, 125, i+1, 31, WHITE, 700)
        mid(x, 188, name.split('.')[-1], 28, c, 600, True)
    line(42, 218, 1038, 218)
    for i, jobs in enumerate([(1,3,5), (2,4)]):
        c = NAVY if i == 0 else TEAL
        x = [38, 631][i]
        box(x, 247, [566,410][i], 122, WHITE, 9, EDGE, 2)
        text(x+24, 320, ['Lake','Hill'][i], 31, c, 700)
        for j, idx in enumerate(jobs):
            m = x + 182 + j*139
            dot(m, 307, 33, c)
            mid(m, 318, idx, 31, WHITE, 700)
            if j+1 < len(jobs):
                arrow(m+49, 307, m+92, c)
    render('segments')

def race():
    rows = data('linux.json')
    assert len(rows) == 61
    names = ['pp17','orl17','closer18:reuse','trial16:reuse','trial16']
    labels = ['PluPlu','Orleans','closer18 / reuse','Trial 16 / reuse','Trial 16']
    canvas(540)
    label(35, 49, 'eight workers')
    label(360, 49, 'elapsed seconds')
    label(900, 49, 'median')
    line(35, 73, 1042, 73)
    x = lambda seconds: 328 + 49*(seconds-8)
    for tick in (8, 10, 12, 14, 16, 18, 20):
        mid(x(tick), 121, tick, 26, MUTED)
        line(x(tick), 137, x(tick), 497)
    for i, name in enumerate(names):
        sample = [v['wall'] for v in rows[13:] if v['name']==name]
        assert len(sample) == 4
        y = 172 + 73*i
        c = NAVY if i<2 else (TEAL if i==2 else RED)
        text(35, y+10, labels[i], 29, c, 600)
        # Vertical shifts distinguish runs which finished very close together.
        line(x(min(sample)), y, x(max(sample)), y, c, 4)
        for time, dy in zip(sorted(sample), [-14, 13, -7, 10]):
            line(x(time), y+dy, x(time), y, c, 2)
            dot(x(time), y+dy, 7, WHITE, c, 3)
        m = median(sample)
        line(x(m), y-21, x(m), y+21, GOLD, 6)
        text(1041, y+11, f'{m:.3f}', 32, c, 700, 'end', True)
    render('race')


def grid():
    raw = data('board-record-25.json')
    assert len(set(raw['manifest']['rows'].values())) == 1
    allrows = ''.join(f'true {f-p}\n' if 0 < p <= f else f'false {f}\n'
                      for f in range(256) for p in range(256))
    assert sha256(allrows.encode()).hexdigest() == raw['manifest']['rows']['lean']
    count = allrows.count('true')
    canvas(568)
    x, top, step = 97, 71, 1.65
    w = 256 * step
    label(x, 48, 'party size')
    box(x, top, w, w, ROSE)
    for f in range(1, 256):
        box(x+step, top + f*step, f*step, step+.5, TEAL)
    # First column is never a booking, even when there are enough seats.
    box(x, top, step, w, RED)
    for n in (0, 128, 255):
        text(x-15, top+(n+.5)*step+8, n, 25, INK, 500, 'end')
        mid(x+(n+.5)*step, top+w+38, n, 25, INK)
    add(f'<text transform="translate(34 301) rotate(-90)" text-anchor="middle" '
        f'font-family="Helvetica Neue,DejaVu Sans,sans-serif" font-size="25" fill="{NAVY}" font-weight="700">FREE SEATS</text>')
    for i, (title, n, color, desc) in enumerate([
        ('boarded', count, TEAL, 'A positive party that fits'),
        ('refused', 65536-count, RED, 'Empty or too large')]):
        y = 108 + 175*i
        box(584, y-15, 24, 24, color)
        label(627, y+5, title)
        text(580, y+78, f'{n:,}', 65, color, 700)
        text(584, y+123, desc, 30)
    line(585, 451, 1039, 451)
    text(584, 495, '256 × 256 pairs of bytes', 31, NAVY, 600)
    render('grid')


def turns():
    record = data('board-record-25.json')
    events, groups = record['events'],record['history']
    assert len(events) == 4 and len(groups) == 3
    canvas(396)
    label(34, 50, 'four lab turns')
    line(34, 70, 1046, 70)
    for i, event in enumerate(events):
        x = 154+257*i
        good = event['event']['result']=='proved'
        c = TEAL if good else RED
        mid(x, 114, ['Original','Repeat','Altered copy','Recovery'][i], 29, INK, 600)
        box(x-111, 136, 222, 59, COOL if good else ROSE, 5)
        mid(x, 175, event['event']['result'], 29, c, 700, True)
        line(x, 195, x, 236, c, 3)
    for i, group in enumerate(groups):
        c = RED if i==1 else TEAL
        x = [43,557,814][i]
        w = 479 if i==0 else 222
        box(x, 231, w, 66, c, 6)
        mid(x+w/2, 274, f"{group['runs']} " + ('runs' if i==0 else 'run'), 31, WHITE, 700)
    line(34, 329, 1046, 329)
    label(34, 370, 'three consecutive results in the history')
    render('turns')


def stack():
    canvas(337)
    label(31, 51, 'the last four writable cells')
    label(778, 51, 'outside the array')
    line(31, 75, 1045, 75)
    for i, label_text in enumerate(['A','B','C','free','—','—']):
        x = 33 + i*170
        color = NAVY if i < 3 else (TEAL if i==3 else RED)
        fill = SAND if i < 3 else (COOL if i==3 else ROSE)
        box(x, 141, 161, 73, fill, 4)
        mid(x+80, 114, 262140+i, 29, color, 600, True)
        mid(x+80, 189, label_text, 36, color, 700)
    line(704, 81, 704, 238, RED, 5)
    line(35, 234, 531, 234, NAVY, 4)
    mid(283, 285, '3 live values fit', 30, NAVY, 600)
    text(704, 285, '16 writes would not', 29, RED, 600)
    render('stack')


def filehash(p):
    return sha256(p.read_bytes()).hexdigest()


def main():
    index = DEST / 'digests.json'
    if '--check' in sys.argv:
        records = json.loads(index.read_text())
        for rel, expected in records.items():
            if filehash(HERE.parent / rel) != expected:
                raise SystemExit('Figure or input changed. Run python3 guide/book/figures.py for ' + rel)
        return
    DEST.mkdir(exist_ok=True)
    SVG.mkdir(exist_ok=True, parents=True)
    ticket()
    levels()
    slots()
    segments()
    race()
    grid()
    turns()
    stack()
    manifest = {str(p.relative_to(HERE.parent)): filehash(p)
                for p in [*sources, Path(__file__).resolve(), *outputs]}
    index.write_text(json.dumps(manifest, sort_keys=True, indent=2) + '\n')
    print(f'{len(outputs)} book figures regenerated')


if __name__ == '__main__':
    main()
