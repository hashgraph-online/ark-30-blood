"""Test the local Git package with a fresh consumer and empty package cache."""

import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from build import LIB, ROOT, digest, platform_id
from package import contents
from review import review_library

CONSUMER = """Package {
    name: "example"
    entry: "example.main"
    toolchain: "0.0.25"
    caps: [.Fs, .Stdio]
    test_caps: [.Clock]
}
"""


def reviewed_files(label, folder):
    record = json.loads((ROOT / "packages/manifest.json").read_bytes())["targets"][label]
    library = (folder / "lib" / LIB).read_bytes()
    if digest(library) != record["library_sha256"] or review_library(library, label) != record["objects"]:
        raise SystemExit(f"Unexpected library for {label}")
    files = contents(label, library)
    expected = {path[6:]: data for path, data in files.items() if path.startswith("ark30/")}
    actual = {f.relative_to(folder).as_posix(): f.read_bytes()
              for f in folder.rglob("*") if f.is_file() and ".blood" not in f.parts}
    if actual != expected:
        raise SystemExit(f"Installed {label} files differ from the source package")
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reviewed", action="store_true", help="install the pinned native kit from HEAD")
    parser.add_argument("--diagnostics", action="store_true", help="also instrument the native Blood tests")
    args = parser.parse_args()
    label, _ = platform_id()
    subdir = f"packages/{label}" if args.reviewed else "ark30"
    files = reviewed_files(label, ROOT / subdir) if args.reviewed else contents()
    with TemporaryDirectory(prefix="ark30-git-") as tmp:
        root = Path(tmp).resolve()
        repo = ROOT if args.reviewed else root / "source"
        app = root / "consumer"
        for path, data in files.items():
            if not args.reviewed and path.startswith("ark30/"):
                target = repo / path
            elif path.startswith("example/") and path != "example/package.blood":
                target = app / path
            else:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        # Exercise a real reference-host transition in both consumer installs.
        # These extra tests and public fixtures stay out of the library.
        (app / "example/fixtures/transition.json").write_bytes((ROOT / "soak/transition.json").read_bytes())
        (app / "example/authority_tests.blood").write_bytes((ROOT / "soak/authority_tests.blood").read_bytes())
        (app / "package.blood").write_text(CONSUMER)
        # The unsigned fixture commit exists only in this temporary repository.
        def git(*args):
            return subprocess.check_output(["git", *args], cwd=repo, text=True).strip()

        if args.reviewed:
            if git("status", "--porcelain", "--", subdir, "packages/manifest.json"):
                raise SystemExit("Test the exact committed package")
        else:
            git("init", "--quiet")
            print(git("status", "--short", "--untracked-files=all"), flush=True)
            git("add", "--", "ark30")
            git("-c", "user.name=Local test", "-c", "user.email=local@example.invalid",
                "commit", "--no-gpg-sign", "-m", "Disposable ARK-30 Blood package")
        rev = git("rev-parse", "HEAD")
        env = dict(os.environ, BLOOD_PKG_CACHE=str(root / "cache"))

        def blood(*args):
            subprocess.run(["blood", *args], cwd=app, env=env, check=True)

        blood("pkg", "add", repo.as_uri(), "--path", subdir, "--name", "ark30",
              "--rev", rev, "--allow-ffi")
        lock = (app / "package.lock").read_text()
        for item in [rev, 'version: "0.4.0"', 'hash: "blake3:', "allow_ffi: true"]:
            if item not in lock:
                raise SystemExit(f"unexpected package.lock, missing {item}")
        blood("pkg", "fetch", "--offline")
        blood("check", "--frozen")
        blood("test", "--engine", "native", "--frozen")
        blood("run", "example.main", "--frozen")
        if args.diagnostics:
            # Instrument the consumer. The linked Rust archive stays unchanged.
            env.update(BLOOD_NO_VERDICT_CACHE="1", UBSAN_OPTIONS="halt_on_error=1",
                       ASAN_OPTIONS="halt_on_error=1")
            for mode in ("--ubsan", "--guard", "--guard=underflow", "--asan"):
                print(f"Running {mode} against the {label} consumer", flush=True)
                blood("test", "--engine", "native", "--release", "--frozen",
                      "--timeout=120", "--show-output", mode)


if __name__ == "__main__":
    main()
