"""Run the pinned ARK-30 consumer continuously in native Blood processes."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import selectors
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from build import LIB, ROOT, digest, platform_id
from test_install import CONSUMER, reviewed_files

PIN = "59ec4a406205db22c91c53029e37a310d7d506f1"
PROFILES = ("classical", "hybrid-standard", "hybrid-protected", "standard", "protected", "root")
SECOND = 1_000_000_000
WORKERS = 2
RSS_LIMIT_KIB = 512 * 1024
GROWTH_LIMIT_KIB = 64 * 1024


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def change_bit(hex_text, index):
    value = bytearray.fromhex(hex_text)
    value[index] ^= 1
    return value.hex()


def trials(data):
    """One independent invalid proof per recorded signature, preserving the envelope."""
    rows = json.loads(data)
    require(tuple(r["profile"] for r in rows) == PROFILES, "wrong OpenSSL fixture order")
    cases = []
    for row in rows:
        proof = row["proof"]
        text = json.dumps(proof, separators=(",", ":"))
        variants = []

        def damage(value, offset):
            require(text.count(value) == 1, "ambiguous signature field")
            variants.append(text.replace(value, change_bit(value, offset)))

        if proof["account_signature"]:
            damage(proof["account_signature"], 0)
        if proof["pq"]:
            sig = proof["pq"]["signatures"]
            # Frozen vector framing. Check the CBOR tags and lengths before
            # changing a byte inside each signature, never the enclosing tags.
            raw = bytes.fromhex(sig)
            if row["profile"].endswith("standard"):
                require(raw[:12].hex() == "a20101028182190101590ced" and len(raw) == 3321, "ML-DSA-65")
                damage(sig, 12)
            else:
                require(raw[:12].hex() == "a20101028282190102591213", "ML-DSA-87")
                damage(sig, 12)
                second = 12 + 4627
                tag = "82190204597460" if row["profile"] == "root" else "82190203593f60"
                require(raw[second:second + 7].hex() == tag and
                        len(raw) == second + 7 + int(tag[-4:], 16), "SLH-DSA")
                damage(sig, second + 7)
        cases.append({"original": row, "damaged": variants})
    require([len(c["damaged"]) for c in cases] == [1, 2, 3, 1, 2, 2], "incomplete signature coverage")
    return cases


def install(app, platform, seconds):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()

    def blood(*args):
        subprocess.run(["blood", *args], cwd=app, env=env, check=True, timeout=180)

    env = dict(os.environ, BLOOD_PKG_CACHE=str(app.parent / "cache"), BLOOD_TOOLCHAIN="local")
    version = subprocess.check_output(["blood", "--version"], text=True, env=env).strip()
    require(version.split()[:2] == ["blood", "0.0.25"], "Blood 0.0.25 required")
    subdir = f"packages/{platform}"
    paths = [subdir, "packages/manifest.json", "example", "ark30", "native",
             "soak/transition.json", "soak/authority_tests.blood"]
    require(not git("diff", "--name-only", PIN, "--", *paths), "source or kit differs from pin")
    files = reviewed_files(platform, ROOT / subdir)
    files["example/authority_tests.blood"] = (HERE / "authority_tests.blood").read_bytes()
    files["example/fixtures/transition.json"] = (HERE / "transition.json").read_bytes()
    for name, data in files.items():
        if name.startswith("example/") and name != "example/package.blood":
            target = app / name
            target.parent.mkdir(exist_ok=True, parents=True)
            if name == "example/main.blood":
                # Retain the demo's expected terms, supply our own program root.
                data = data.split(b"pub fn main()", 1)[0]
            if name in ("example/proof_tests.blood", "example/wallet_tests.blood",
                        "example/authority_tests.blood"):
                # Blood excludes *_tests.blood from executables. Share the
                # exact same fixture definitions with both tests and worker.
                helpers, tests = data.split(b'\ntest "', 1)
                target.with_name(target.stem + "_helpers.blood").write_bytes(helpers)
                data = b'namespace example\n\ntest "' + tests
            target.write_bytes(data)
    manifest = CONSUMER.replace(".Stdio]", ".Stdio, .Clock]").replace("    test_caps: [.Clock]\n", "")
    (app / "package.blood").write_text(manifest)
    (app / "example/worker.blood").write_bytes((HERE / "worker.blood").read_bytes())
    cases = trials(files["example/fixtures/openssl-v1.json"])
    (app / "cases.json").write_text(json.dumps(cases, separators=(",", ":")))
    (app / "duration.json").write_text(str(seconds * SECOND))
    blood("pkg", "add", ROOT.as_uri(), "--path", subdir, "--name", "ark30", "--rev", PIN, "--allow-ffi")
    lock = (app / "package.lock").read_text()
    for field in [PIN, 'version: "0.4.0"', 'hash: "blake3:', "allow_ffi: true"]:
        require(field in lock, f"missing lock field {field}")
    blood("pkg", "fetch", "--offline")
    blood("check", "--frozen")
    blood("test", "--engine", "native", "--release", "--frozen")
    blood("build", "example.main", "--release", "--frozen", "-o", str(app / "worker"))
    # Negative control. A release executable that ignores assertions could
    # otherwise report a pass even if it accepted every invalid signature.
    trial_file = app / "cases.json"
    original = trial_file.read_bytes()
    cases[0]["damaged"][0] = json.dumps(cases[0]["original"]["proof"])
    trial_file.write_text(json.dumps(cases, separators=(",", ":")))
    probe = subprocess.run([app / "worker"], cwd=app, capture_output=True, timeout=15)
    diagnostic = probe.stderr + probe.stdout
    require(probe.returncode != 0 and b"assertion_failed" in diagnostic and
            b"example.proofs" in diagnostic, f"failed negative control {diagnostic[:300]!r}")
    trial_file.write_bytes(original)
    print("Negative control detected a valid proof placed among expected rejections", flush=True)
    return {
        "negative_control": "assertion_failed in example.proofs",
        "platform": platform, "blood": version, "package_commit": PIN,
        "harness_commit": git("rev-parse", "HEAD"),
        "harness_dirty": bool(git("status", "--porcelain", "--", "soak", ".github/workflows/soak.yml")),
        "library_sha256": digest(files[f"ark30/lib/{LIB}"]),
        "registry": json.loads((ROOT / "native/upstream.json").read_bytes()),
        "cargo_lock_sha256": digest(files["ark30/Cargo.lock"]),
        "executable_sha256": digest((app / "worker").read_bytes()),
        "cases_sha256": digest((app / "cases.json").read_bytes()),
        "fixture_sha256": {n: digest(d) for n, d in files.items() if n.startswith("example/fixtures/")},
        "run_id": os.environ.get("GITHUB_RUN_ID"), "attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
        "seconds": seconds, "workers": WORKERS,
    }


def watch(app, output, index, seconds):
    samples = []
    start_utc = utc()
    start = time.monotonic_ns()
    previous = start
    cycles = elapsed = 0
    baseline = peak = 0
    target = seconds * SECOND
    with (output / f"worker-{index}.jsonl").open("x") as log, selectors.DefaultSelector() as events:
        with subprocess.Popen([app / "worker"], cwd=app, stdout=subprocess.PIPE, bufsize=0) as proc:
            events.register(proc.stdout, selectors.EVENT_READ)
            try:
                while True:
                    require(events.select(timeout=45), f"worker {index} stalled")
                    line = proc.stdout.readline(128)
                    if not line:
                        break
                    now = time.monotonic_ns()
                    count, ns, worst = map(int, line.split())
                    require(count > cycles and ns > elapsed, "non-increasing worker progress")
                    require(0 < worst < 30 * SECOND and now - previous < 45 * SECOND, "slow cycle or heartbeat")
                    require(now - start <= target + 60 * SECOND, "worker exceeded time budget")
                    cycles, elapsed, previous = count, ns, now
                    rss = None
                    # The last line is followed immediately by process exit.
                    if target - elapsed > 2 * SECOND:
                        rss = int(subprocess.check_output(
                            ["ps", "-p", str(proc.pid), "-o", "rss="], text=True, timeout=5))
                        baseline = baseline or rss
                        peak = max(peak, rss)
                    sample = {"cycles": count, "elapsed_ns": ns, "worst_cycle_ns": worst,
                              "host_ns": now - start, "rss_kib": rss}
                    print(json.dumps(sample), file=log, flush=True)
                    samples.append(sample)
                    if len(samples) % 6 == 0 or len(samples) == 1 or elapsed >= target:
                        print(f"worker {index} {sample}", flush=True)
                    require(peak <= RSS_LIMIT_KIB and peak - baseline <= GROWTH_LIMIT_KIB, "RSS limit")
                require(proc.wait(timeout=5) == 0, f"worker {index} exited {proc.returncode}")
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
    runtime = time.monotonic_ns() - start
    require(runtime >= target and elapsed >= target and cycles > 0, "incomplete duration")
    require(abs(runtime - elapsed) < 5 * SECOND, "host and worker clocks disagree")
    require(seconds < 60 or baseline > 0, "no RSS samples")
    return {"worker": index, "started": start_utc, "finished": utc(), "host_ns": runtime,
            "elapsed_ns": elapsed, "cycles": cycles, "worst_cycle_ns": samples[-1]["worst_cycle_ns"],
            "samples": len(samples), "initial_rss_kib": baseline, "peak_rss_kib": peak,
            "trace_sha256": digest((output / f"worker-{index}.jsonl").read_bytes())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=3600)
    parser.add_argument("--out", type=Path, required=True, help="new result directory")
    parser.add_argument("--expect", help="required native host label on CI")
    args = parser.parse_args()
    label, _ = platform_id()
    require(1 <= args.seconds <= 86400, "duration must be between 1 s and 24 h")
    require(not args.expect or label == args.expect, f"unexpected host {label}")
    output = args.out.resolve()
    output.mkdir(parents=True, exist_ok=False)
    with TemporaryDirectory(prefix="ark30-soak-") as tmp:
        app = Path(tmp).resolve() / "consumer"
        app.mkdir()
        report = install(app, label, args.seconds)
        (output / "inputs.json").write_text(json.dumps(report, indent=2) + "\n")
        if args.expect:
            require(not report["harness_dirty"], "uncommitted test harness")
        print(f"Starting {WORKERS} workers for {args.seconds}s on {label}", flush=True)
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            futures = [pool.submit(watch, app, output, i, args.seconds) for i in range(1, WORKERS + 1)]
            results = [f.result() for f in futures]
        report.update(results=results, cycles=sum(r["cycles"] for r in results),
                      status="pass" if args.seconds >= 3600 else "smoke-pass")
        (output / "result.json").write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    main()
