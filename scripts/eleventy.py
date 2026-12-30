"""Inspect Eleventy books in the active Bindery catalog."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

HOME = Path(__file__).resolve().parents[1]
CONFIG = HOME / 'config/eleventy'
READER = ['assets/js/' + name + '.js' for name in ('icons', 'search-ui', 'search', 'book-viewer')]


def read(path):
    return json.loads(path.read_text())


def catalog():
    return [r['name'] for r in read(HOME / 'structure/repos.json')['repos']
            if r['status'] == 'active' and r.get('format') == 'eleventy']


def digest(data):
    return hashlib.sha256(data).hexdigest()


def contract():
    import jsonschema
    data = read(CONFIG / 'profiles.json')
    jsonschema.validate(data, read(CONFIG / 'schema.json'))
    return data


def resolve(book, scripts, rules):
    markers = {'cnxml': '.gitmodules', 'markdown': 'SUMMARY.md', 'latex': 'chapter-print.njk'}
    families = [key for key, path in markers.items() if (book / path).is_file()]
    if len(families) != 1:
        raise ValueError(f'expected one source family, found {families}')
    family = families[0]
    profile = rules['families'][family]
    figures = (book / 'scripts/convert-figures.js').exists()
    for capability, present in {
        'pdf': (book / 'scripts/generate-pdf-parallel.js').exists(),
        'volumes': (book / 'volumes.njk').exists(),
        'vendor': 'update:vendor' in scripts,
        'figures': 'convert-figures.js' in scripts.get('prebuild', ''),
    }.items():
        if present != (figures if capability == 'figures' else profile[capability]):
            raise ValueError(f'{family} capability mismatch: {capability}')
    if 'VERCEL' not in (book / 'eleventy.config.js').read_text():
        raise ValueError('missing root hosting support')
    steps = ['npm ci']
    if profile['vendor']:
        steps.append('npm run update:vendor')
    steps.append('npm run build')
    if family == 'markdown':
        steps.append('npm run generate:search-index')
    else:
        if 'verify' not in scripts or 'build-index.js' not in scripts.get('postbuild', ''):
            raise ValueError('missing verification or search preparation')
        steps.append('npm run verify')
    return dict(family=family, **profile, figures=figures, root=True, build=steps)


def inspect(book, rules):
    errors = []
    if not book.is_dir():
        return {'book': book.name, 'errors': ['missing checkout']}
    files = ['eleventy.config.js', 'package.json', 'package-lock.json',
             '.github/workflows/ci.yml', '.github/workflows/deploy.yml',
             'scripts/build-index.js', 'sw.njk', *READER]
    hashes = {}
    for name in files:
        path = book / name
        if path.is_file():
            hashes[name] = digest(path.read_bytes())
        else:
            errors.append('missing ' + name)
    pkg = read(book / 'package.json')
    lock = read(book / 'package-lock.json')['packages']
    version = pkg['devDependencies']['@11ty/eleventy']
    if lock['node_modules/@11ty/eleventy']['version'] != version:
        errors.append('package-lock.json differs from Eleventy pin')
    if version != rules['eleventy'] or pkg['packageManager'] != rules['packageManager']:
        errors.append('toolchain drift in package.json')
    profile = resolve(book, pkg['scripts'], rules)
    tracked = subprocess.check_output(
        ['git', 'ls-files', '--', '_site', 'node_modules', 'generated', 'pdf-output'],
        cwd=book, text=True).splitlines()
    if tracked:
        errors.append(f'{len(tracked)} tracked build products')
    return dict(book=book.name, profile=profile, errors=errors, hashes=hashes, tracked=tracked,
                eleventy=version, manager=pkg['packageManager'], scripts=pkg['scripts'],
                submodules=(book / '.gitmodules').exists())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['audit'])
    parser.add_argument('--book', choices=catalog(), action='append')
    parser.add_argument('--root', type=Path, default=HOME.parent)
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--ci', action='store_true', help='fail on drift')
    args = parser.parse_args()
    rules = contract()
    rows = []
    for name in args.book or catalog():
        try:
            row = inspect(args.root / name, rules)
        except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
            row = dict(book=name, errors=[str(exc)])
        rows.append(row)
    if args.json:
        print(json.dumps(rows, indent=2))
    else:
        for row in rows:
            print(row['book'], ', '.join(row['errors']) or 'OK')
        print(sum(not r['errors'] for r in rows), 'of', len(rows), 'conform')
    return int(args.ci and any(row['errors'] for row in rows))


if __name__ == '__main__':
    raise SystemExit(main())
