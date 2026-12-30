"""Show AVIF web copies while keeping the source JPEGs auditable.

The source manifest lists each copy a page displays under `web_assets`, with the
JPEG it came from and its checksum, so checks can trace a page back to its source.
"""
from hashlib import sha256
from pathlib import PurePosixPath
import re

LOCAL_JPEG = re.compile(r'(?<![\w/.])/?images/[^\s)`"\']+?\.jpe?g(?![\w.])', re.I)


def checksum(path):
    return sha256(path.read_bytes()).hexdigest()


def use_web_images(root, text, web_assets):
    """Point local JPEG references at their AVIF copies and record those copies."""
    def replace(match):
        source = match[0].lstrip('/')
        copy = PurePosixPath(source).with_suffix('.avif').as_posix()
        if not (root / copy).is_file():
            return match[0]
        web_assets[copy] = {'source': source, 'sha256': checksum(root / copy)}
        return match[0][:-len(source)] + copy
    return LOCAL_JPEG.sub(replace, text)


def displayed_sources(paths, web_assets):
    """Return displayed paths together with the JPEG behind each recorded copy."""
    shown = set(paths)
    return shown | {'/' + web_assets[p.lstrip('/')]['source']
                    for p in shown if p.lstrip('/') in web_assets}


def web_image_errors(root, web_assets):
    errors = []
    for name, record in sorted(web_assets.items()):
        if record['source'].rpartition('.')[0] != name.rpartition('.')[0]:
            errors.append(f'Web image does not match its source: {name}')
        if not (root / record['source']).is_file():
            errors.append(f'Missing source of web image: {record["source"]}')
        if not (root / name).is_file() or checksum(root / name) != record['sha256']:
            errors.append(f'Missing or modified web image: {name}')
    return errors
