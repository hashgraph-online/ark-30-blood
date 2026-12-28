"""Build and check the native ARK-30 Blood library on its target machine."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tomllib

from review import members, review_library

ROOT = Path(__file__).resolve().parent
LIB = "libark30_blood_040.a"
MANIFEST = ["--manifest-path", "native/Cargo.toml"]
FIXTURES = (
    "preview.txt", "sample/evidence.json", "sample/receipt.json", "sample/pin.txt",
    "openssl-v1.json", "dual.json", "dual-reversed.json",
)
HOSTS = {
    ("Darwin", "arm64"): ("macos-arm64", "aarch64-apple-darwin"),
    ("Linux", "aarch64"): ("linux-arm64", "aarch64-unknown-linux-gnu"),
    ("Linux", "x86_64"): ("linux-x86_64", "x86_64-unknown-linux-gnu"),
}


def platform_id():
    host = platform.system(), platform.machine()
    if host not in HOSTS:
        raise SystemExit(f"Unsupported host {host}")
    return HOSTS[host]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check_registry():
    """Refuse a path override, extra Adaptive features or a changed package pin."""
    pin = json.loads((ROOT / "native/upstream.json").read_bytes())
    manifest = tomllib.loads((ROOT / "native/Cargo.toml").read_text())
    spec = manifest["dependencies"]["ark30_adaptive"]
    if spec != {"package": pin["name"], "version": "=" + pin["version"],
                "default-features": False, "features": pin["features"]} or "patch" in manifest:
        raise SystemExit("Unexpected Adaptive dependency or registry override")
    packages = tomllib.loads((ROOT / "native/Cargo.lock").read_text())["package"]
    upstream = [p for p in packages if p["name"] == pin["name"]]
    if len(upstream) != 1 or any(upstream[0].get(k) != pin[k] for k in ("version", "source", "checksum")):
        raise SystemExit("Adaptive registry or checksum mismatch")
    if any(p.get("source") != pin["source"] for p in packages if p["name"] != "ark30-blood"):
        raise SystemExit("Unexpected non-registry dependency")
    graph = json.loads(subprocess.check_output([
        "cargo", "+1.88.0", "metadata", *MANIFEST, "--format-version", "1", "--locked", "--offline",
    ], cwd=ROOT))
    resolved = [p for p in graph["packages"] if p["name"] == pin["name"]]
    if (len(resolved) != 1 or resolved[0]["source"] != pin["source"] or
            resolved[0]["version"] != pin["version"]):
        raise SystemExit("Unexpected resolved Adaptive package")
    node = next(n for n in graph["resolve"]["nodes"] if n["id"] == resolved[0]["id"])
    if sorted(node["features"]) != pin["features"]:
        raise SystemExit(f"Unexpected Adaptive features {node['features']}")
    print(f"Verified {pin['name']} {pin['version']} from crates.io  {pin['checksum']}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="also check Rust and Blood")
    args = parser.parse_args()
    label, target = platform_id()
    check_registry()
    rust = subprocess.check_output(["rustc", "+1.88.0", "-vV"], text=True)
    if f"host: {target}" not in rust.splitlines():
        raise SystemExit(f"Expected native rustc for {target}")
    print(f"Building {label} on {target}", flush=True)
    flags = [
        f"--remap-path-prefix={Path.home()}=/home/build",
        f"--remap-path-prefix={ROOT}=/ark-30-blood",
    ]
    env = dict(os.environ, CARGO_ENCODED_RUSTFLAGS="\x1f".join(flags))

    def run(*command):
        print("+", *command, flush=True)
        subprocess.run(command, cwd=ROOT, env=env, check=True)

    cargo = ["cargo", "+1.88.0"]
    options = [*MANIFEST, "--target-dir", "native/target", "--target", target,
               "--release", "--locked", "--offline"]
    run(*cargo, "build", *options)
    source = ROOT / "native/target" / target / "release" / LIB
    data = source.read_bytes()
    home = os.fsencode(Path.home())
    prebuilt = set()
    if label == "macos-arm64" and home in data:
        libdir = subprocess.check_output(
            ["rustc", "+1.88.0", "--target", target, "--print", "target-libdir"], text=True
        ).strip()
        for rlib in Path(libdir).glob("libcompiler_builtins-*.rlib"):
            prebuilt.update(hashlib.sha256(obj).digest() for obj in members(rlib.read_bytes()))
    count = review_library(data, label, home, os.fsencode(ROOT), prebuilt)
    print(f"Verified {count} native objects for {label}", flush=True)
    folder = ROOT / "ark30/lib"
    folder.mkdir(exist_ok=True)
    shutil.copyfile(source, folder / LIB)
    print(f"{digest(data)}  {LIB}", flush=True)
    if args.check:
        run(*cargo, "fmt", *MANIFEST, "--all", "--", "--check")
        run(*cargo, "clippy", *options, "--workspace", "--all-targets", "--", "-D", "warnings")
        run(*cargo, "test", *options, "--workspace")
        run("blood", "check", "--frozen")
        run("blood", "lint", "--frozen")
        run("blood", "test", "--engine", "native", "--release", "--frozen")
        run("blood", "run", "example.main", "--release", "--frozen")


if __name__ == "__main__":
    main()
