"""Build identical offline copies of the reviewed H5P runtime from one prepared catalog."""
import argparse
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED


def pack(libraries, output):
    if not list(libraries.glob("*/library.json")):
        raise ValueError("Expected prepared H5P libraries")
    with ZipFile(output, "w") as archive:
        for path in sorted(libraries.rglob("*")):
            if path.is_file():
                info = ZipInfo(path.relative_to(libraries).as_posix())
                archive.writestr(info, path.read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=9)
    return sha256(output.read_bytes()).hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("libraries", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(pack(args.libraries, args.output))
