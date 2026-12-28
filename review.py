"""Review native archive members and compare a built kit to this checkout."""

import argparse
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile


def members(data):
    """Read the GNU and BSD ar formats emitted by rustc, ignoring only index tables."""
    if not data.startswith(b"!<arch>\n"):
        raise ValueError("Invalid ar magic")
    offset = 8
    while offset < len(data):
        header = data[offset:offset + 60]
        if len(header) != 60 or header[58:] != b"\x60\n":
            raise ValueError("Invalid ar header")
        name = header[:16].rstrip()
        size = int(header[48:58])
        offset += 60
        if size <= 0 or offset + size + size % 2 > len(data):
            raise ValueError("Invalid ar size")
        obj = data[offset:offset + size]
        offset += size + size % 2
        if name.startswith(b"#1/"):
            length = int(name[3:])
            if not 0 < length < len(obj):
                raise ValueError("Invalid BSD filename")
            name, obj = obj[:length].rstrip(b"\0"), obj[length:]
        if name not in (b"/", b"//", b"/SYM64/", b"__.SYMDEF", b"__.SYMDEF SORTED"):
            yield obj


def architecture(obj):
    if len(obj) < 32:
        raise ValueError("Truncated object")
    if obj[:8] == bytes.fromhex("cffaedfe0c000001") and obj[12:16] == b"\x01\0\0\0":
        return "macos-arm64"
    if obj[:6] == b"\x7fELF\x02\x01" and obj[16:18] == b"\x01\0":
        return {183: "linux-arm64", 62: "linux-x86_64"}.get(int.from_bytes(obj[18:20], "little"))
    return None


def review_library(data, label, home=None, checkout=None, prebuilt=frozenset()):
    if checkout and checkout in data:
        raise ValueError("Checkout path in archive")
    count = inherited = 0
    for obj in members(data):
        if architecture(obj) != label:
            raise ValueError(f"Unexpected object {count} for {label}")
        count += 1
        if home and home in obj:
            # Apple's hosted runner home can also occur inside rustc's own
            # compiler_builtins. Accept only byte-identical toolchain objects.
            if sha256(obj).digest() not in prebuilt:
                raise ValueError("Build home in application object")
            inherited += obj.count(home)
    if not count or (home and inherited != data.count(home)):
        raise ValueError("Empty archive or build home in archive metadata")
    return count


def review_kit(path, label, expected):
    from build import LIB
    from package import contents

    digest = sha256(path.read_bytes()).hexdigest()
    if digest != expected:
        raise ValueError("Unexpected ZIP digest")
    prefix = f"ark-30-blood-0.4.0-{label}/"
    with ZipFile(path) as z:
        info = z.infolist()
        if sum(f.file_size for f in info) > 64 * 1024 * 1024 or any(
                (f.external_attr >> 16) & 0o170000 == 0o120000 for f in info):
            raise ValueError("Oversized kit or link")
        data = z.read(prefix + f"ark30/lib/{LIB}")
        count = review_library(data, label)
        files = contents(label, data)
        if sorted(z.namelist()) != sorted(prefix + key for key in files):
            raise ValueError("Unexpected, missing or duplicate files")
        for name, value in files.items():
            if z.read(prefix + name) != value:
                raise ValueError(f"Mismatch for {name}")
    print(f"{label}  {count} objects  {len(files)} files")
    print(f"{digest}  {path.name}")
    print(f"{sha256(data).hexdigest()}  {LIB}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", type=Path)
    parser.add_argument("platform", choices=["macos-arm64", "linux-arm64", "linux-x86_64"])
    parser.add_argument("sha256", help="Expected kit digest from the reviewed build log")
    args = parser.parse_args()
    review_kit(args.zip, args.platform, args.sha256)
