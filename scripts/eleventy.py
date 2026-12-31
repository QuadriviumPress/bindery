"""Inspect Eleventy books in the active Bindery catalog."""
import argparse
import base64
import collections
import fnmatch
import functools
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

HOME = Path(__file__).resolve().parents[1]
CONFIG = HOME / 'config/eleventy'
FILES = CONFIG / 'files'
PACKAGES = ('eleventy-reader', 'eleventy-tools')
# Local copies of these would shadow the package versions.
READER = ['assets/css/theme.css', 'assets/css/print.css'] + [
    'assets/js/' + name + '.js'
    for name in ('icons', 'search-ui', 'search', 'book-viewer', 'book-config', 'util')]


def read(path):
    return json.loads(path.read_text())


def records():
    return {r['name']: r for r in read(HOME / 'structure/repos.json')['repos']
            if r['status'] == 'active' and r.get('format') == 'eleventy'}


def catalog():
    return list(records())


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
        'pdf': any((book / name).exists() for name in ('chapter-print.njk', 'SUMMARY.md')),
        'volumes': (book / 'volumes.njk').exists(),
        'vendor': 'update:vendor' in scripts,
        'figures': 'convert-figures.js' in scripts.get('prebuild', ''),
    }.items():
        if present != (figures if capability == 'figures' else profile[capability]):
            raise ValueError(f'{family} capability mismatch: {capability}')
    if 'configureBook(' not in (book / 'eleventy.config.js').read_text():
        raise ValueError('eleventy.config.js does not use configureBook')
    steps = ['npm ci', 'npm run book:audit']
    if profile['vendor']:
        steps.append('npm run update:vendor')
    steps.append('npm run build')
    if family == 'markdown':
        steps.append('npm run generate:search-index')
    else:
        if 'verify' not in scripts:
            raise ValueError('missing verification')
        steps.append('npm run verify')
    steps.append('node scripts/verify-site.mjs')
    return dict(family=family, **profile, figures=figures, root=True, build=steps)


def inspect(book, rules):
    errors = []
    if not book.is_dir():
        return {'book': book.name, 'errors': ['missing checkout']}
    files = ['eleventy.config.js', 'package.json', 'package-lock.json',
             '.github/workflows/ci.yml', '.github/workflows/deploy.yml',
             'sw.njk', '.eleventyignore']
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
        ('.eleventyignore', '.bindery'),
        ('.github/workflows/ci.yml', 'npm run book:check'),
        ('sw.njk', 'name.startsWith(SCOPE)' if family == 'markdown' else 'key.startsWith(SCOPE)'),
    ]:
        if (book / name).exists() and marker not in (book / name).read_text():
            errors.append(f'{name} missing {marker}')
    # The packed tools use the book's own copies of these.
    needed = {'cnxml': ['cheerio', 'minisearch'],
              'latex': ['cheerio', 'minisearch', '@playwright/test'],
              'markdown': ['minisearch', '@playwright/test']}[family]
    for name in needed:
        if name not in pkg['devDependencies']:
            errors.append('shared tools need ' + name)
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
REGISTRY = 'https://registry.npmjs.org/'


def layers(name, family, rules):
    """Template folders that apply to a book, from general to specific."""
    found = ['all'] + ([] if family == 'markdown' else ['converted']) + [family]
    return found + [group for group, patterns in rules['groups'].items()
                    if any(fnmatch.fnmatch(name, pattern) for pattern in patterns)]


def owned(name, family, rules):
    files = {}
    for layer in layers(name, family, rules):
        for path in sorted((FILES / layer).rglob('*')):
            if path.is_file():
                target = path.relative_to(FILES / layer).as_posix()
                if target in files:
                    raise ValueError(f'{target} belongs to more than one layer')
                files[target] = path.read_bytes()
    return files


def facts(name, family):
    """Book details from the catalog, read by the shared tools."""
    record = records()[name]
    source = record['source'] or {}
    return dict(name=name, family=family, title=source.get('title') or record['displayName'],
                author=source.get('author'), license=source.get('license'),
                siteUrl=record['deployedUrl'],
                repositoryUrl='https://github.com/QuadriviumPress/' + name)


def commands(profile):
    scripts = {f'book:{cmd}': f'eleventy-tools {cmd}'
               for cmd in ('assets', 'build', 'check', 'release', 'serve', 'verify')}
    # Audit and cleanup work even before npm ci.
    scripts['book:clean'] = 'node .bindery/clean.mjs'
    scripts['book:audit'] = 'node .bindery/check.mjs'
    if profile.get('pdf'):
        scripts['book:pdf'] = 'eleventy-tools pdf'
    if profile['family'] == 'markdown':
        scripts['verify'] = 'node scripts/verify-site.mjs'
    else:
        scripts['postbuild'] = 'eleventy-tools search'
    if profile['family'] == 'latex':
        scripts['generate:pdf'] = 'eleventy-tools print'
    if profile.get('vendor'):
        scripts['update:mathjax'] = 'eleventy-tools vendor ' + profile['math']
        scripts['update:minisearch'] = 'eleventy-tools vendor minisearch'
    return scripts


@functools.cache
def packed(name):
    source = HOME / 'packages' / name
    with tempfile.TemporaryDirectory() as folder:
        subprocess.run(['npm', 'pack', '--ignore-scripts', '--silent', '--pack-destination', folder],
                       cwd=source, check=True, stdout=subprocess.DEVNULL)
        return read(source / 'package.json'), next(Path(folder).glob('*.tgz')).read_bytes()


@functools.cache
def registry_integrity(spec):
    return json.loads(subprocess.check_output(
        ['npm', 'view', spec, 'dist.integrity', '--json', '--registry=' + REGISTRY], text=True))


def dependencies(book, pkg, files, registry):
    lock = read(book / 'package-lock.json')
    entries = lock['packages']
    shared = {}
    for name in PACKAGES:
        meta, data = packed(name)
        path = f'.bindery/{name}.tgz'
        key = meta['name']
        version = meta['version']
        integrity = 'sha512-' + base64.b64encode(hashlib.sha512(data).digest()).decode()
        if registry:
            spec = version
            resolved = f'{REGISTRY}{key}/-/{name}-{version}.tgz'
        else:
            files[path] = data
            spec = resolved = 'file:' + path
        pkg['devDependencies'][key] = spec
        entries['']['devDependencies'][key] = spec
        entry = dict(version=version, resolved=resolved, integrity=integrity,
                     dev=True, license=meta['license'])
        for field in ('bin', 'engines'):
            if field in meta:
                entry[field] = meta[field]
        entries['node_modules/' + key] = shared[key] = entry
    if lock != read(book / 'package-lock.json'):
        files['package-lock.json'] = (json.dumps(lock, indent=2, ensure_ascii=False) + '\n').encode()
    return shared


def guide(book, profile, registry):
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
    lines += ['', 'Run `npm exec -- eleventy-tools --help` to list shared commands.',
              'Commit exact npm pins and lockfile together.' if registry else
              'Keep the package archives and lockfile together until the npm release is available.']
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


def managed(book, profile, registry=False):
    files = owned(book.name, profile['family'], contract())
    files['.bindery/book.json'] = (
        json.dumps(facts(book.name, profile['family']), indent=2, ensure_ascii=False) + '\n').encode()
    files['.bindery/clean.mjs'] = (CONFIG / 'clean.mjs').read_bytes()
    files['.bindery/check.mjs'] = (CONFIG / 'check.mjs').read_bytes()
    files['.bindery/README.md'] = guide(book, profile, registry)
    files['.github/actions/eleventy-setup/action.yml'] = (CONFIG / 'setup.yml').read_bytes()
    files['.github/workflows/deploy.yml'] = (CONFIG / 'deploy.yml').read_bytes()
    if profile['family'] != 'markdown':
        files['.github/workflows/ci.yml'] = (CONFIG / 'ci.yml').read_bytes()
    files['scripts/verify-site.mjs'] = (CONFIG / 'verify-site.mjs').read_bytes()
    return files


def sync(book, profile, apply=False, registry=False):
    """Compare only owned fields. Refuse changed or unrecognized local files."""
    pkg = read(book / 'package.json')
    manifest = book / MANIFEST
    old = read(manifest) if manifest.exists() else {'files': {}, 'scripts': {}}
    scripts = commands(profile)
    # After a book adopts npm, ordinary audits and syncs keep its exact pins.
    registry = registry or bool(old.get('registry'))
    files = managed(book, profile, registry)
    shared = dependencies(book, pkg, files, registry)
    rules = contract()
    versions = {'@11ty/eleventy': rules['eleventy']}
    versions.update({key: entry['version'] for key, entry in shared.items()})
    state = dict(files={k: digest(v) for k, v in files.items() if k != 'package-lock.json'},
                 scripts=scripts, packages=versions, packageManager=rules['packageManager'])
    changes, conflicts, remove = [], [], []
    if registry:
        state['registry'] = {key: entry['integrity'] for key, entry in shared.items()}
    current_deps = read(book / 'package.json')['devDependencies']
    for key in shared:
        path = '.bindery/' + key.split('/')[1] + '.tgz'
        previous = old.get('packages', {}).get(key) if old.get('registry') else 'file:' + path
        if current_deps.get(key) not in (None, previous, pkg['devDependencies'][key]):
            conflicts.append('devDependencies.' + key)
        if registry:
            archive = book / path
            if archive.is_symlink() or not archive.resolve().is_relative_to(book.resolve()):
                raise ValueError('unsafe archive ' + path)
            if archive.exists():
                if digest(archive.read_bytes()) != old['files'].get(path):
                    conflicts.append(path)
                else:
                    remove.append(path)
                    changes.append('remove ' + path)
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
        if registry and pending:
            for key, expected in state['registry'].items():
                spec = key + '@' + versions[key]
                if registry_integrity(spec) != expected:
                    raise ValueError('npm integrity differs for ' + spec)
        for name, data in pending.items():
            target = book / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            if target.suffix == '.sh':
                target.chmod(0o755)
        for name in remove:
            (book / name).unlink()
    return changes + list(pending), conflicts


def duplicates(root, rows, allowed):
    """Find unmanaged source files repeated byte for byte in several books."""
    copies = collections.defaultdict(list)
    for row in rows:
        book = root / row['book']
        known = set(managed(book, row['profile']))
        for name in subprocess.check_output(['git', 'ls-files'], cwd=book, text=True).splitlines():
            path = book / name
            if (name in known or name.startswith('.bindery/') or path.suffix not in SOURCES
                    or not path.is_file() or any(fnmatch.fnmatch(name, p) for p in allowed)):
                continue
            copies[name, digest(path.read_bytes())].append(row['book'])
    return [f'{name} is identical in ' + ', '.join(books)
            for (name, _), books in sorted(copies.items()) if len(books) > 1]


SOURCES = {'.js', '.mjs', '.njk', '.css', '.sh', '.yml', '.html'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['audit', 'sync', 'matrix'])
    parser.add_argument('--book', choices=catalog(), action='append')
    parser.add_argument('--root', type=Path, default=HOME.parent)
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--ci', action='store_true', help='fail on drift')
    parser.add_argument('--apply', action='store_true', help='write planned sync changes')
    parser.add_argument('--registry', action='store_true',
                        help='switch sync to exact npmjs.org pins after publication')
    args = parser.parse_args()
    if args.registry and args.command != 'sync':
        parser.error('--registry requires sync')
    if args.apply and args.command != 'sync':
        parser.error('--apply requires sync')
    rules = contract()
    rows = []
    for name in args.book or catalog():
        try:
            row = inspect(args.root / name, rules)
            if 'profile' in row:
                changes, conflicts = sync(args.root / name, row['profile'], args.apply, args.registry)
                if args.apply and changes and not conflicts:
                    row = inspect(args.root / name, rules)
                packages = {}
                for package in PACKAGES:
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
    repeated = []
    if len(rows) > 1 and all('profile' in row for row in rows):
        repeated = duplicates(args.root, rows, rules['independent'])
    if args.command == 'matrix' and all('profile' in row for row in rows):
        print(matrix(rows))
    elif args.json:
        print(json.dumps(rows, indent=2))
    else:
        for row in rows:
            print(row['book'], ', '.join(row['errors']) or 'OK')
        for line in repeated:
            print('Share through config/eleventy/files:', line)
        print(sum(not r['errors'] for r in rows), 'of', len(rows), 'conform')
    return int((args.ci or args.apply or args.command == 'matrix')
               and (any(row['errors'] for row in rows) or bool(repeated and args.ci)))


if __name__ == '__main__':
    raise SystemExit(main())
