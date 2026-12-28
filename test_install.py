"""Rehearse blood pkg add against a disposable file:// repository and empty cache."""

import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from package import contents

CONSUMER = """Package {
    name: "example"
    entry: "example.main"
    toolchain: "0.0.25"
    caps: [.Fs, .Stdio]
    test_caps: [.Clock]
}
"""


def main():
    files = contents()
    with TemporaryDirectory(prefix="ark30-git-") as tmp:
        root = Path(tmp).resolve()
        repo, app = root / "source", root / "consumer"
        for path, data in files.items():
            if path.startswith("ark30/"):
                target = repo / path
            elif path.startswith("example/") and path != "example/package.blood":
                target = app / path
            else:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        (app / "package.blood").write_text(CONSUMER)
        # The unsigned fixture commit exists only in this temporary repository.
        def git(*args):
            return subprocess.check_output(["git", *args], cwd=repo, text=True).strip()

        git("init", "--quiet")
        print(git("status", "--short", "--untracked-files=all"), flush=True)
        git("add", "--", "ark30")
        git("-c", "user.name=Local test", "-c", "user.email=local@example.invalid",
            "commit", "--no-gpg-sign", "-m", "Disposable ARK-30 Blood package")
        rev = git("rev-parse", "HEAD")
        env = dict(os.environ, BLOOD_PKG_CACHE=str(root / "cache"))

        def blood(*args):
            subprocess.run(["blood", *args], cwd=app, env=env, check=True)

        blood("pkg", "add", repo.as_uri(), "--path", "ark30", "--name", "ark30",
              "--rev", rev, "--allow-ffi")
        lock = (app / "package.lock").read_text()
        for item in [rev, 'version: "0.4.0"', 'hash: "blake3:', "allow_ffi: true"]:
            if item not in lock:
                raise SystemExit(f"unexpected package.lock, missing {item}")
        blood("pkg", "fetch", "--offline")
        blood("check", "--frozen")
        blood("test", "--engine", "native", "--frozen")
        blood("run", "example.main", "--frozen")


if __name__ == "__main__":
    main()
