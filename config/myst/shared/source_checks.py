"""Shared checks for imported HTML source indexes and asset ledgers."""
import hashlib
import re
from html.parser import HTMLParser
from source_archive import original_pages


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class SourceIndex(HTMLParser):
    def __init__(self):
        super().__init__()
        self.heading = False
        self.pages = set()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'h3':
            self.heading = True
        if tag == 'a' and self.heading and attrs.get('href', '').endswith('.html'):
            self.pages.add(attrs['href'])

    def handle_endtag(self, tag):
        if tag == 'h3':
            self.heading = False


def image_paths(text):
    return set(re.findall(r'!\[[^\n]*?\]\(([^\s)]+)', text) +
               re.findall(r'\{figure\}\s+([^\s]+)', text))


def verify_index(ROOT, manifest, errors, page_count, chapter_count):
    index = SourceIndex()
    original = original_pages(ROOT) / 'index.html'
    index.feed(original.read_text(encoding='utf-8'))
    if sha(original) != manifest['index_sha256']:
        errors.append('Source table of contents checksum mismatch.')
    pages = manifest['pages']
    if {p['source'] for p in pages} != index.pages or len(pages) != page_count or len(index.pages) != page_count:
        errors.append(f'Import must cover all {page_count} top-level source pages exactly once.')
    chapters = [p for p in pages if p['file'].startswith('chapters/')]
    numbers = [int(re.match(r'Chapter (\d+):', p['title'])[1]) for p in chapters]
    if numbers != list(range(1, chapter_count + 1)):
        errors.append(f'All {chapter_count} chapters must be present, in order.')


def verify_assets(ROOT, manifest, errors, restricted_hashes, documents):
    for name, asset in manifest['assets'].items():
        path = ROOT / name
        if not path.is_file() or sha(path) != asset['sha256']:
            errors.append(f'Missing or modified book asset: {name}')
        for field in ('credit', 'license', 'source', 'alt'):
            if not asset.get(field):
                errors.append(f'Missing asset {field}: {name}')
    for path in (ROOT / 'images').rglob('*'):
        if path.is_file() and sha(path) in restricted_hashes:
            errors.append(f'Restricted/replaced source bytes found: {path}')
    toc = (ROOT / 'myst.yml').read_text()
    for name in documents:
        if name not in toc:
            errors.append(f'Page missing from TOC: {name}')
