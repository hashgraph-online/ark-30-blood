"""Create and exercise a private Blood kit on the build host."""

import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from build import FIXTURES, LIB, ROOT, platform_id

LABEL, _ = platform_id()
NAME = f"ark-30-blood-0.4.0-{LABEL}"
FILES = (
    "workspace.blood", "package.lock",
    "ark30/package.blood", "ark30/bridge.blood", "ark30/verify.blood",
    "ark30/verify_tests.blood", "ark30/wallet.blood", f"ark30/lib/{LIB}",
    "example/package.blood", "example/main.blood", "example/receipt_tests.blood",
    "example/proof_tests.blood", "example/wallet_tests.blood",
    *(f"example/fixtures/{name}" for name in FIXTURES),
)


def contents(label=LABEL, library=None):
    native = f"ark30/lib/{LIB}"
    files = {name: (ROOT / name).read_bytes() for name in FILES if name != native}
    files[native] = (ROOT / native).read_bytes() if library is None else library
    files["README.md"] = (ROOT / "KIT.md").read_text().replace("BUILD_TARGET", label).encode()
    files["ark30/Cargo.lock"] = (ROOT / "native/Cargo.lock").read_bytes()
    for notice in ("LICENSE", "LICENSE-APACHE", "NOTICE"):
        files[f"ark30/{notice}"] = (ROOT / notice).read_bytes()
    files["SHA256SUMS"] = "".join(
        f"{sha256(data).hexdigest()}  {path}\n" for path, data in sorted(files.items())
    ).encode()
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expect", choices=[LABEL], help="check runner architecture")
    parser.add_argument("--out", type=Path, default=ROOT / "out")
    output = parser.parse_args().out.resolve() / f"{NAME}.zip"
    output.parent.mkdir(exist_ok=True)
    if output.exists() or output.with_suffix(".zip.sha256").exists():
        parser.error("choose another output directory with --out")
    version = subprocess.check_output(["blood", "--version"], text=True)
    if version.split()[:2] != ["blood", "0.0.25"]:
        parser.error("use the Blood 0.0.25 toolchain")
    subprocess.run([sys.executable, "-B", "-m", "unittest", "test_review"], cwd=ROOT, check=True)
    subprocess.run([sys.executable, "-B", ROOT / "build.py", "--check"], check=True)
    subprocess.run([sys.executable, "-B", ROOT / "test_install.py"], check=True)
    with TemporaryDirectory(prefix="ark-30-blood-") as folder:
        archive = Path(folder) / "kit.zip"
        files = contents()
        with ZipFile(archive, "x") as z:
            for name, data in sorted(files.items()):
                z.writestr(ZipInfo(f"{NAME}/{name}"), data, compress_type=ZIP_DEFLATED)
        with ZipFile(archive) as z:
            for name, data in files.items():
                if z.read(f"{NAME}/{name}") != data:
                    raise SystemExit(f"kit mismatch for {name}")
            z.extractall(folder)
        kit = Path(folder) / NAME
        for command in (["check"], ["lint"], ["test", "--engine", "native"],
                        ["run", "example.main"]):
            subprocess.run(["blood", *command, "--frozen"], cwd=kit, check=True)
        binary = Path(folder) / "verify"
        subprocess.run(["blood", "build", "example.main", "--release", "--frozen",
                        "-o", binary], cwd=kit, check=True)
        subprocess.run([binary], cwd=kit, check=True)
        subprocess.run(["file", binary], check=True)
        if LABEL.startswith("linux"):
            subprocess.run(["readelf", "-d", binary], check=True)
        else:
            subprocess.run(["otool", "-L", binary], check=True)
        data = archive.read_bytes()
        with output.open("xb") as destination:
            destination.write(data)
        checksum = f"{sha256(data).hexdigest()}  {output.name}\n"
        output.with_suffix(".zip.sha256").write_text(checksum)
        print(checksum, end="")


if __name__ == "__main__":
    main()
