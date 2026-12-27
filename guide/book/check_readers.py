"""Match all three electronic readers against the numbered chapter list."""
from html.parser import HTMLParser
from pathlib import Path
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent


class Headings(HTMLParser):
    def __init__(self):
        super().__init__()
        self.titles = []
        self.current = None

    def handle_starttag(self, tag, attrs):
        classes = dict(attrs).get('class', '').split()
        if 'header-section-number' in classes or 'toc-section-number' in classes:
            raise ValueError('The publisher added automatic numbers to the manuscript')
        if tag == 'h1' and 'title' not in classes:
            self.current = []

    def handle_data(self, data):
        if self.current is not None:
            self.current.append(data)

    def handle_endtag(self, tag):
        if tag == 'h1' and self.current is not None:
            self.titles.append(' '.join(''.join(self.current).split()))
            self.current = None


def check(label, documents, expected):
    actual = []
    for text in documents:
        reader = Headings()
        reader.feed(text)
        reader.close()
        actual.extend(reader.titles)
    if len(actual) != len(expected):
        raise ValueError(f'{label} has {len(actual)} chapter titles, expected {len(expected)}')
    for found, title in zip(actual, expected):
        if found.replace('’', "'") != title:
            raise ValueError(f'{label} printed {found!r}, expected {title!r}')


def main(dist):
    expected = (HERE / 'build/contents.txt').read_text().splitlines()
    check('Complete HTML', [(dist/'blean.html').read_text()], expected)
    chapters = dist/'blean-chapters'
    check('Contents page', [(chapters/'index.html').read_text()], [])
    files = sorted(chapters.glob('chapter-*.html'))
    if len(files) != len(expected):
        raise ValueError('Missing a chapter in the split reader')
    for chapter, title in zip(files, expected):
        check(chapter.name, [chapter.read_text()], [title])
    with ZipFile(dist/'blean.epub') as book:
        docs = sorted(n for n in book.namelist() if Path(n).match('*/text/ch[0-9]*.xhtml'))
        check('EPUB', [book.read(n).decode() for n in docs], expected)
    print(f'{len(expected)} titles match in the EPUB and both HTML readers')


if __name__ == '__main__':
    main(Path(sys.argv[1]))
