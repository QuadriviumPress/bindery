"""Import combined HTML chapters from Saylor and Lardbucket editions."""
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote, urlsplit

from bs4 import BeautifulSoup

WRITER = 'markdown+tex_math_dollars+pipe_tables-simple_tables-multiline_tables-grid_tables-subscript-superscript'


def label(value):
    return 'src-' + re.sub(r'[^a-zA-Z0-9-]', '-', value).lower()


def pandoc(html):
    result = subprocess.run(['pandoc', '-f', 'html-native_divs-native_spans', '-t', WRITER,
                             '--wrap=none'], input=html, text=True, capture_output=True, check=True)
    if result.stderr:
        raise RuntimeError(result.stderr)
    return result.stdout.strip()


def clean_math(match):
    return clean_math_text(match[0])


def clean_math_text(value):
    symbols = {'·': r'\cdot ', '∣': r'\mid ', '≡': r'\equiv ',
               '→': r'\rightarrow ', 'µ': r'\mu ', '‾': r'\overline{\phantom{M}}'}
    # Symbols embedded in a MathML text run must leave TeX's text mode.
    def text_run(m):
        content = m[1]
        for symbol, command in symbols.items():
            content = content.replace(symbol, '}' + command + r'\text{')
        return r'\text{' + content + '}'
    value = re.sub(r'\\text\{([^{}]*)\}', text_run, value)
    for symbol, command in symbols.items():
        value = value.replace(symbol, command)
    # Pandoc sometimes emits a TeX spacing backslash at the end of a block.
    value = re.sub(r'(?<!\\)\\\s*(?=\$\$$)', '', value)
    return value


def discover_pages(source):
    index = BeautifulSoup((source / 'index.html').read_text(), 'html.parser')
    entries = []
    for item in index.select('#toc-top-ul > li'):
        link = item.select_one('h3 a')
        number = re.match(r'Chapter (\d+):', link.get_text())
        slug = re.sub(r'^s\d+-', '', Path(link['href']).stem)
        if number:
            output = f'chapters/ch-{int(number[1]):02d}-{slug}.md'
        elif link.get_text().startswith('Appendix') or 'Credits' in link.get_text():
            output = f'appendices/{slug}.md'
        else:
            output = f'front/{slug}.md'
        entries.append({'source': link['href'], 'file': output, 'title': link.get_text(),
                        'body': BeautifulSoup((source / link['href']).read_text(), 'html.parser').select_one('#book-content')})
    return index, entries


def rewrite_links(index, entries, upstream):
    # The upstream exposes both combined chapters and section pages. Map both
    # URL forms, plus the original publisher's identifier-based links.
    ids = {tag['id']: entry['file'] for entry in entries for tag in entry['body'].select('[id]')}
    urls = {entry['source']: entry['file'] for entry in entries}
    for item in index.select('#toc-top-ul > li'):
        parent = item.select_one('h3 a')['href']
        for link in item.select('a[href]'):
            urls[link['href']] = urls[parent]
    referenced = set()
    fallbacks = []
    for entry in entries:
        for a in entry['body'].select('a[href]'):
            href = a['href']
            parsed = urlsplit(href)
            if parsed.scheme or parsed.netloc:
                continue
            fragment = unquote(parsed.fragment)
            if fragment in ids:
                a['href'] = '/' + ids[fragment] + '#' + label(fragment)
                referenced.add(fragment)
            elif parsed.path in urls and not fragment:
                a['href'] = '/' + urls[parsed.path]
            elif parsed.path == 'index.html':
                a['href'] = '/index.md'
            else:
                # Keep a traceable source link for defects already in the source.
                target = parsed.path if parsed.path.endswith('.html') else entry['source']
                a['href'] = upstream + target + ('#' + fragment if fragment else '')
                fallbacks.append({'page': entry['file'], 'href': href, 'fallback': a['href']})
    return referenced, fallbacks


def convert_tables(body, token):
    # List tables keep equations and multiline cell content in MyST's
    # parser. Expand source spans into an explicit rectangular grid.
    for table in reversed(list(body.select('table'))):
        rows = table.find_all('tr', recursive=False)
        if not rows:
            rows = [r for section in table.find_all(['thead', 'tbody', 'tfoot'], recursive=False)
                    for r in section.find_all('tr', recursive=False)]
        if not rows:
            continue
        grid = {}
        width = 0
        for row_index, row in enumerate(rows):
            column = 0
            for cell in row.find_all(['td', 'th'], recursive=False):
                while (row_index, column) in grid:
                    column += 1
                for dr in range(int(cell.get('rowspan', 1))):
                    for dc in range(int(cell.get('colspan', 1))):
                        grid[row_index + dr, column + dc] = str(cell)
                column += int(cell.get('colspan', 1))
            width = max(width, column)
        replacement = BeautifulSoup('<div><ul></ul></div>', 'html.parser').div
        outer = replacement.ul
        for row_index in range(len(rows)):
            row_item = BeautifulSoup('<li><ul></ul></li>', 'html.parser').li
            for column in range(width):
                cell_item = BeautifulSoup('<li></li>', 'html.parser').li
                cell = BeautifulSoup(grid.get((row_index, column), '<td></td>'), 'html.parser').find()
                for child in list(cell.contents):
                    cell_item.append(child.extract())
                if not cell_item.get_text(strip=True) and not cell_item.find(['img', 'math']):
                    cell_item.string = '\u00a0'
                row_item.ul.append(cell_item)
            outer.append(row_item)
        headers = len(table.thead.find_all('tr', recursive=False)) if table.thead else (1 if rows[0].find('th') else 0)
        # Nested source tables receive a shorter fence than their container.
        depth = len(table.find_parents('table'))
        fence = '`' * (8 - min(depth, 1))
        table.insert_before(token(f'{fence}{{list-table}}\n:header-rows: {headers}', block=True))
        table.insert_after(token(fence, block=True))
        table.replace_with(replacement)


def chapter_question(path):
    """Append the edition's opening question after its chapter navigation."""
    reviews = json.loads(Path(__file__).with_name('chapter-questions.json').read_text(encoding='utf-8'))
    question, answer = reviews[path.name]
    if not question.endswith('?') or not answer.strip():
        raise ValueError(f'Incomplete study question for {path}')
    return f'\n\n```{{admonition}} {question}\n:class: dropdown qp-review qp-chapter\n\n{answer}\n```'
