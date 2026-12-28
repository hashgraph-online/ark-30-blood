"""Plan an ARK-30 install, try a local consumer, or check an existing Blood app."""

import argparse
import json
import os
from pathlib import Path
import platform
import shlex
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from build import HOSTS, LIB, digest

REPO = "hashgraph-online/ark-30-blood"
PIN = "59ec4a406205db22c91c53029e37a310d7d506f1"
BLOOD = "0.0.25"
SOURCE = ROOT / "onboarding"
ADAPTER = Path("ark30agent/agent.blood")
SKILL = Path(".agents/skills/ark30-blood")


class Problem(Exception):
    def __init__(self, code, hint):
        self.code, self.hint = code, hint
        super().__init__(hint)


def host():
    key = platform.system(), platform.machine()
    if key not in HOSTS or (key[0] == "Linux" and platform.libc_ver()[0] != "glibc"):
        raise Problem("unsupported-host", "Use ARM64 macOS or glibc Linux on ARM64 or x86-64.")
    return HOSTS[key][0]


def plan(label):
    return ["blood", "pkg", "add", f"github:{REPO}@{PIN}", "--path", f"packages/{label}",
            "--name", "ark30", "--allow-ffi"]


def blood(cwd, *args):
    command = ["blood", *args]
    try:
        proc = subprocess.run(command, cwd=cwd, capture_output=True, text=True, timeout=150,
                              env=dict(os.environ, BLOOD_TOOLCHAIN="local"))
    except FileNotFoundError:
        raise Problem("missing-blood", f"Install Blood {BLOOD} and put blood on PATH.") from None
    except subprocess.TimeoutExpired:
        raise Problem("timeout", f"Check the local toolchain. Timed out running {shlex.join(command)}.") from None
    if proc.returncode:
        # Tool output can contain paths and source text. Keep it out of model input.
        raise Problem("blood-failed", f"Inspect {shlex.join(command)} locally in the package.")
    return proc.stdout.strip()


def toolchain(cwd):
    if blood(cwd, "--version").split()[:2] != ["blood", BLOOD]:
        raise Problem("wrong-blood", f"Use Blood {BLOOD} on PATH.")


def verified(label):
    # Import only on a supported host. Reuse the native release's archive and file checks.
    from test_install import reviewed_files
    try:
        return reviewed_files(label, ROOT / "packages" / label)
    except (SystemExit, ValueError, OSError, KeyError):
        raise Problem("kit-mismatch", "Restore the reviewed package from a clean clone.") from None


def check_dependency(info, label):
    src = info.get("source", {})
    if (not info.get("ok") or info.get("name") != "ark30" or info.get("version") != "0.4.0"
            or info.get("test_only") is not False or src.get("kind") != "git"
            or src.get("url") != f"https://github.com/{REPO}.git"
            or src.get("rev") != PIN or src.get("commit") != PIN or src.get("path") != f"packages/{label}"):
        raise Problem("wrong-package", "Run plan and compare the repository, revision and package path.")
    if info.get("allow_ffi") is not True or info.get("caps") != []:
        raise Problem("wrong-grants", "Review the direct ark30 dependency. It needs FFI and no host capabilities.")
    if not info.get("cached") or not info.get("cache_path"):
        raise Problem("uncached", "Fetch the locked package with blood pkg fetch, then retry.")


def doctor(project, label):
    if not (project / "package.blood").is_file():
        raise Problem("missing-manifest", "Select the Blood package directory containing package.blood.")
    toolchain(project)
    info = json.loads(blood(project, "pkg", "info", "ark30", "--frozen", "--json"))
    check_dependency(info, label)
    blood(project, "pkg", "fetch", "--offline")
    cached = Path(info["cache_path"])
    files = verified(label)
    for name, data in files.items():
        if name.startswith("ark30/"):
            path = cached / name[6:]
            if path.is_symlink() or not path.is_file() or path.read_bytes() != data:
                raise Problem("cache-mismatch", "The cached package differs from the reviewed files.")
    blood(project, "check", "--frozen")
    return {"librarySha256": digest(files[f"ark30/lib/{LIB}"]), "frozen": True}


def attach(project, skill):
    """Install optional source only. Never overwrite a different file or follow a directory link."""
    sources = {ADAPTER: SOURCE / ADAPTER}
    if skill:
        for name in ("SKILL.md", "agents/openai.yaml"):
            sources[SKILL / name] = ROOT / SKILL / name
    pending = {}
    for rel, src in sources.items():
        data = src.read_bytes()
        dest = project / rel
        for parent in rel.parents:
            folder = project / parent
            if folder.is_symlink() or (folder.exists() and not folder.is_dir()):
                raise Problem("unsafe-directory", f"Use a normal directory for {parent}.")
        if dest.is_symlink() or (dest.exists() and (not dest.is_file() or dest.read_bytes() != data)):
            raise Problem("file-conflict", f"Review the existing {rel}. No files were replaced.")
        if not dest.exists():
            pending[rel] = data
    written = []
    try:
        for rel, data in pending.items():
            dest = project / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as f:
                f.write(data)
            written.append(rel)
        blood(project, "check", "--frozen")
        blood(project, "show", "ark30agent.report", "--frozen")
    except (OSError, Problem):
        # Roll back only files just created here and still byte-identical.
        for rel in written:
            path = project / rel
            if not path.is_symlink() and path.is_file() and path.read_bytes() == pending[rel]:
                path.unlink()
        raise
    return {"added": [str(p) for p in written], "adapter": str(ADAPTER), "skill": skill}


def demo(directory, label):
    toolchain(ROOT)
    if not shutil.which("clang"):
        raise Problem("missing-clang", "Install a native Clang toolchain.")
    files = verified(label)
    if directory.exists() or directory.is_symlink():
        raise Problem("destination-exists", "Choose a new directory. Existing projects use doctor and attach.")
    directory.mkdir()
    for name, data in files.items():
        if name.startswith("ark30/"):
            target = directory / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    (directory / "workspace.blood").write_text(
        'Workspace { toolchain: "0.0.25", members: ["ark30", "demo"] }\n')
    app = directory / "demo"
    (app / "fixtures").mkdir(parents=True)
    for name in ("main.blood", "agent_tests.blood", "package.blood", "fixtures/expected-payload.hex"):
        shutil.copyfile(SOURCE / "demo" / name, app / name)
    (app / ADAPTER.parent).mkdir()
    shutil.copyfile(SOURCE / ADAPTER, app / ADAPTER)
    shutil.copyfile(ROOT / "soak/transition.json", app / "fixtures/transition.json")
    blood(directory, "pkg", "lock", "--offline")
    blood(directory, "check", "--frozen")
    blood(directory, "lint", "--frozen")
    blood(directory, "test", "--engine", "native", "--release", "--frozen")
    reports = json.loads(blood(directory, "run", "demo.main", "--release", "--frozen"))
    expected = {"history": "historical", "proof": "proof-candidate",
                "review": "awaiting-consent", "changed": "rejected"}
    if reports != {k: {"status": code, "canExecute": False, "committed": False, "delivery": "unknown"}
                   for k, code in expected.items()}:
        raise Problem("unexpected-report", "Review the fixture and adapter before continuing.")
    return {"reports": reports, "synthetic": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, help_text in [
        ("plan", "print the pinned install command without changing a project"),
        ("demo", "run the offline example and native tests with the bundled reviewed library"),
        ("doctor", "verify a Git-installed ark30 package, cache and frozen project"),
        ("attach", "check a Git-installed app and add the read-only adapter without overwriting files"),
    ]:
        cmd = commands.add_parser(name, help=help_text)
        cmd.add_argument("--json", action="store_true", help="write one JSON result to stdout")
        if name == "demo":
            cmd.add_argument("--out", type=Path, help="keep the workspace in a new directory")
        if name in ("doctor", "attach"):
            cmd.add_argument("project", type=Path)
        if name == "attach":
            cmd.add_argument("--skill", action="store_true", help="also install the project-local coding skill")
    args = parser.parse_args()
    result = {"command": args.command, "version": "0.4.0", "revision": PIN, "blood": BLOOD}
    try:
        label = host()
        result["target"] = label
        if args.command == "plan":
            result["argv"] = plan(label)
        elif args.command == "demo":
            if args.out:
                result.update(demo(args.out.absolute(), label))
            else:
                with TemporaryDirectory(prefix="ark30-demo-") as tmp:
                    result.update(demo(Path(tmp).resolve() / "starter", label))
        else:
            project = args.project.resolve()
            result.update(doctor(project, label))
            if args.command == "attach":
                result.update(attach(project, args.skill))
        result["ok"] = True
    except Problem as e:
        result.update(ok=False, error=e.code, hint=e.hint)
    except (OSError, ValueError):
        result.update(ok=False, error="local-io", hint="Check the path, permissions and Blood toolchain.")
    if args.json:
        print(json.dumps(result, separators=(",", ":")))
    elif not result["ok"]:
        print(result["hint"], file=sys.stderr)
    elif args.command == "plan":
        print(shlex.join(result["argv"]))
    elif args.command == "demo":
        print(f"Native checks passed on {label}. Synthetic inputs only.")
        for key, item in result["reports"].items():
            print(f"  {key:<10} {item['status']}")
        print("No signature requested. No decision committed. Delivery unknown.")
        if args.out:
            print(f"Workspace saved in {args.out}")
    else:
        print(f"Verified ark30 0.4.0 on {label} at {PIN}. Frozen check passed.")
        if args.command == "attach":
            print("Added " + ", ".join(result["added"]) if result["added"] else "Already installed.")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
