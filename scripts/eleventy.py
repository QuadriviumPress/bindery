"""Inspect Eleventy books in the active Bindery catalog."""
import argparse
import base64
import functools
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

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
    steps = ['npm ci', 'npm run book:audit']
    if profile['vendor']:
        steps.append('npm run update:vendor')
    steps.append('npm run build')
    if family == 'markdown':
        steps.append('npm run generate:search-index')
    else:
        if 'verify' not in scripts or 'build-index.js' not in scripts.get('postbuild', ''):
            raise ValueError('missing verification or search preparation')
        steps.append('npm run verify')
    steps.append('node scripts/verify-site.mjs')
    return dict(family=family, **profile, figures=figures, root=True, build=steps)


def inspect(book, rules):
    errors = []
    if not book.is_dir():
        return {'book': book.name, 'errors': ['missing checkout']}
    files = ['eleventy.config.js', 'package.json', 'package-lock.json',
             '.github/workflows/ci.yml', '.github/workflows/deploy.yml',
             'scripts/build-index.js', 'sw.njk', '.eleventyignore']
    for path in READER:
        if (book / path).exists():
            errors.append('reader shadowed by ' + path)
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
    family = profile['family']
    for name, marker in [
        ('eleventy.config.js', f"addReader(eleventyConfig, '{family}')"),
        ('scripts/build-index.js', 'writeIndex(MiniSearch,'),
        ('.eleventyignore', '.bindery'),
        ('.github/workflows/ci.yml', 'npm run book:check'),
        ('sw.njk', 'name.startsWith(SCOPE)' if family == 'markdown' else 'key.startsWith(SCOPE)'),
    ]:
        if (book / name).exists() and marker not in (book / name).read_text():
            errors.append(f'{name} missing {marker}')
    if pkg['scripts']['build'] != 'eleventy':
        errors.append('unexpected build command')
    tracked = subprocess.check_output(
        ['git', 'ls-files', '--', '_site', 'node_modules', 'generated', 'pdf-output'],
        cwd=book, text=True).splitlines()
    if tracked:
        errors.append(f'{len(tracked)} tracked build products')
    return dict(book=book.name, profile=profile, errors=errors, hashes=hashes, tracked=tracked,
                eleventy=version, manager=pkg['packageManager'], scripts=pkg['scripts'],
                submodules=(book / '.gitmodules').exists())


MANIFEST = '.bindery/eleventy.json'


def commands(profile, name):
    pdf = 'node node_modules/@quadriviumpress/eleventy-tools/pdf.js ' + name
    return {
        **({'book:pdf': pdf} if profile.get('pdf') else {}),
        'book:release': 'npm run book:check' + (
            ' && npm run book:pdf && npm run book:check && ' + pdf + ' --verify'
            if profile.get('pdf') else ''),
        'book:assets': 'npm run update:vendor --if-present',
        'book:build': 'npm run book:assets && npm run build' + (
            ' && npm run generate:search-index' if profile['family'] == 'markdown' else ''),
        'book:clean': 'node .bindery/clean.mjs',
        'book:audit': 'node .bindery/check.mjs',
        'book:check': 'npm run book:audit && npm run book:build && npm run book:verify',
        'book:verify': ('npm run verify && ' if profile['family'] != 'markdown' else '') + 'node scripts/verify-site.mjs',
        **({
            'update:mathjax': 'node node_modules/@quadriviumpress/eleventy-tools/vendor.js ' + profile['math'],
            'update:minisearch': 'node node_modules/@quadriviumpress/eleventy-tools/vendor.js minisearch',
        } if profile.get('vendor') else {}),
        'book:serve': 'npm run book:assets && npm run serve',
        **({'verify': 'node scripts/verify-site.mjs'} if profile['family'] == 'markdown' else {}),
    }


@functools.cache
def packed(name):
    source = HOME / 'packages' / name
    with tempfile.TemporaryDirectory() as folder:
        subprocess.run(['npm', 'pack', '--ignore-scripts', '--silent', '--pack-destination', folder],
                       cwd=source, check=True, stdout=subprocess.DEVNULL)
        return read(source / 'package.json'), next(Path(folder).glob('*.tgz')).read_bytes()


def dependencies(book, pkg, files):
    lock = read(book / 'package-lock.json')
    entries = lock['packages']
    for name in ['eleventy-reader', 'eleventy-tools']:
        meta, data = packed(name)
        path = f'.bindery/{name}.tgz'
        files[path] = data
        key = meta['name']
        spec = 'file:' + path
        pkg['devDependencies'][key] = spec
        entries['']['devDependencies'][key] = spec
        integrity = base64.b64encode(hashlib.sha512(data).digest()).decode()
        entries['node_modules/' + key] = dict(version=meta['version'], resolved=spec,
                                             integrity='sha512-' + integrity, dev=True,
                                             license=meta['license'])
    if lock != read(book / 'package-lock.json'):
        files['package-lock.json'] = (json.dumps(lock, indent=2, ensure_ascii=False) + '\n').encode()


def guide(book, profile):
    lines = [
        f'# Maintaining {book.name}',
        '',
        'Generated by Bindery. Edit the Eleventy contract there and run',
        f'`scripts/quire eleventy sync --book {book.name} --apply` to update.',
        '',
        'Use Node 26 and npm 11. Run these commands from the book root.',
        '',
        ('1. Run `git submodule update --init --recursive` for CNXML sources, then install dependencies with `npm ci`.'
         if profile['family'] == 'cnxml' else '1. Install dependencies with `npm ci`.'),
    ]
    if profile.get('figures'):
        lines.append('2. Install the figure tools listed in `.github/actions/eleventy-setup/action.yml`.')
    lines += [
        '',
        '- `npm run book:clean` removes ignored build outputs with Git. Preview with `npm run book:clean -- --dry-run`.',
        '- `npm run book:serve` starts the development server on port 4000.',
        '- `npm run book:check` prepares assets, builds HTML and search, and verifies the site.',
        '- `npm run book:release` prepares the final Pages artifact in `_site`.',
    ]
    if profile['family'] == 'markdown':
        lines += ['', 'Install qpdf to assemble chapters from the introduction and section PDFs.']
    if profile.get('pdf'):
        lines += ['', 'Run `npx playwright install chromium` before a release. The release',
                  'generates PDFs from the first build and checks them after the final build.']
    lines += ['', 'Keep the package archives and lockfile together. They allow installation',
              'without a Bindery checkout. Review changes to local renderers separately.']
    return ('\n'.join(lines) + '\n').encode()


def matrix(rows):
    lines = ['# Eleventy capability matrix', '',
             'Generated by `scripts/quire eleventy matrix` from the active catalog and checkouts.',
             '', '| Book | Family | Math | Volume templates | Figure conversion | Chapter PDFs |',
             '| --- | --- | --- | --- | --- | --- |']
    for row in sorted(rows, key=lambda x: x['book']):
        p = row['profile']
        flags = ['yes' if p[key] else 'no' for key in ('volumes', 'figures', 'pdf')]
        lines.append('| ' + ' | '.join([row['book'], p['family'], p['math'], *flags]) + ' |')
    return '\n'.join(lines)


def managed(book, profile):
    files = {}
    files['.bindery/clean.mjs'] = (CONFIG / 'clean.mjs').read_bytes()
    files['.bindery/check.mjs'] = (CONFIG / 'check.mjs').read_bytes()
    files['.bindery/README.md'] = guide(book, profile)
    files['.github/actions/eleventy-setup/action.yml'] = (CONFIG / 'setup.yml').read_bytes()
    files['.github/workflows/deploy.yml'] = (CONFIG / 'deploy.yml').read_bytes()
    if profile['family'] != 'markdown':
        files['.github/workflows/ci.yml'] = (CONFIG / 'ci.yml').read_bytes()
    files['scripts/verify-site.mjs'] = (CONFIG / 'verify-site.mjs').read_text().replace(
        '@BOOK@', book.name).encode()
    return files


def sync(book, profile, apply=False):
    """Compare only owned fields. Refuse changed or unrecognized local files."""
    pkg = read(book / 'package.json')
    manifest = book / MANIFEST
    old = read(manifest) if manifest.exists() else {'files': {}, 'scripts': {}}
    scripts = commands(profile, book.name)
    files = managed(book, profile)
    dependencies(book, pkg, files)
    rules = contract()
    versions = {'@11ty/eleventy': rules['eleventy']}
    for name in ('eleventy-reader', 'eleventy-tools'):
        meta, _ = packed(name)
        versions[meta['name']] = meta['version']
    state = dict(files={k: digest(v) for k, v in files.items() if k != 'package-lock.json'},
                 scripts=scripts, packages=versions, packageManager=rules['packageManager'])
    changes, conflicts = [], []
    for key, current in read(book / 'package.json')['devDependencies'].items():
        if key in versions and current != pkg['devDependencies'][key]:
            conflicts.append('devDependencies.' + key)
    for key, value in scripts.items():
        current = pkg['scripts'].get(key)
        if current != value:
            changes.append('package.json scripts.' + key)
            if current is not None and current != old['scripts'].get(key):
                conflicts.append(key)
            pkg['scripts'][key] = value
    if pkg != read(book / 'package.json'):
        files['package.json'] = (json.dumps(pkg, indent=2, ensure_ascii=False) + '\n').encode()
    files[MANIFEST] = (json.dumps(state, indent=2, sort_keys=True) + '\n').encode()
    pending = {}
    for name, data in files.items():
        target = book / name
        if not target.resolve().is_relative_to(book.resolve()) or target.is_symlink():
            raise ValueError('unsafe sync target ' + name)
        if target.exists():
            current = target.read_bytes()
            if current == data:
                continue
            if name not in (MANIFEST, 'package.json', 'package-lock.json') and digest(current) != old['files'].get(name):
                conflicts.append(name)
        pending[name] = data
    if apply and not conflicts:
        for name, data in pending.items():
            target = book / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    return changes + list(pending), conflicts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['audit', 'sync', 'matrix'])
    parser.add_argument('--book', choices=catalog(), action='append')
    parser.add_argument('--root', type=Path, default=HOME.parent)
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--ci', action='store_true', help='fail on drift')
    parser.add_argument('--apply', action='store_true', help='write planned sync changes')
    args = parser.parse_args()
    if args.apply and args.command != 'sync':
        parser.error('--apply requires sync')
    rules = contract()
    rows = []
    for name in args.book or catalog():
        try:
            row = inspect(args.root / name, rules)
            if 'profile' in row:
                changes, conflicts = sync(args.root / name, row['profile'], args.apply)
                if args.apply and changes and not conflicts:
                    row = inspect(args.root / name, rules)
                packages = {}
                for package in ('eleventy-reader', 'eleventy-tools'):
                    meta, _ = packed(package)
                    entry = read(args.root / name / 'package-lock.json')['packages'].get(
                        'node_modules/' + meta['name'], {})
                    packages[package] = dict(installed=entry.get('version'), target=meta['version'])
                row.update(changes=changes, conflicts=conflicts, packages=packages)
                if conflicts:
                    row['errors'].append('local changes: ' + ', '.join(conflicts))
                if changes and not args.apply:
                    row['errors'].append('pending: ' + ', '.join(changes))
        except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
            row = dict(book=name, errors=[str(exc)])
        rows.append(row)
    if args.command == 'matrix' and all('profile' in row for row in rows):
        print(matrix(rows))
    elif args.json:
        print(json.dumps(rows, indent=2))
    else:
        for row in rows:
            print(row['book'], ', '.join(row['errors']) or 'OK')
        print(sum(not r['errors'] for r in rows), 'of', len(rows), 'conform')
    return int((args.ci or args.apply or args.command == 'matrix') and any(row['errors'] for row in rows))


if __name__ == '__main__':
    raise SystemExit(main())
