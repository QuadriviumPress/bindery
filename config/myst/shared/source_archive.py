"""Read and preserve the original combined HTML independently of editable Markdown."""
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import Path as ZipPath, ZipFile, ZipInfo, ZIP_DEFLATED


def original_pages(root):
    folder = root / 'source'
    return ZipPath(folder / 'originals.zip')


def preserve_pages(root, source, manifest):
    expected = {'index.html': manifest.get('index_sha256')}
    for page in manifest['pages']:
        name = page['source']
        if name != Path(name).name or not name.endswith('.html') or name in expected:
            raise ValueError(f'Unexpected source page {name}')
        expected[name] = page['source_sha256']
    dest = root / 'source/originals.zip'
    dest.parent.mkdir(exist_ok=True)
    with NamedTemporaryFile(dir=dest.parent, delete=False) as temp:
        path = Path(temp.name)
    try:
        with ZipFile(path, 'w') as archive:
            for name, checksum in sorted(expected.items()):
                data = (source / name).read_bytes()
                if checksum and sha256(data).hexdigest() != checksum:
                    raise ValueError(f'Source changed during conversion: {name}')
                archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED, compresslevel=9)
        path.replace(dest)
    finally:
        path.unlink(missing_ok=True)
