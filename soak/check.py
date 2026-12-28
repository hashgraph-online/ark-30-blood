"""Validate a complete three-platform, one-hour Blood soak from saved CI artifacts."""

import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import subprocess

from run import (GROWTH_LIMIT_KIB, PIN, ROOT, RSS_LIMIT_KIB, SECOND, WORKERS,
                 digest, require, trials)
from build import FIXTURES, LIB

HOUR = 3600 * SECOND


def check_worker(folder, result, index):
    path = folder / f"worker-{index}.jsonl"
    data = path.read_bytes()
    require(result["worker"] == index and digest(data) == result["trace_sha256"], f"bad trace {path}")
    samples = [json.loads(line) for line in data.splitlines()]
    require(len(samples) == result["samples"] and len(samples) >= 81, "missing heartbeats")
    cycles = elapsed = host = worst = 0
    memory = []
    for point in samples:
        ns = point["elapsed_ns"]
        ticks = point["host_ns"]
        require(point["cycles"] > cycles and elapsed < ns <= elapsed + 45 * SECOND, "worker stalled")
        require(host < ticks <= host + 45 * SECOND and abs(ticks - ns) < 5 * SECOND, "clock mismatch")
        require(worst <= point["worst_cycle_ns"] < 30 * SECOND, "cycle timeout")
        if HOUR - ns > 2 * SECOND:
            rss = point["rss_kib"]
            require(isinstance(rss, int) and 0 < rss <= RSS_LIMIT_KIB, "bad RSS sample")
            memory.append(rss)
        cycles, elapsed, host, worst = point["cycles"], ns, ticks, point["worst_cycle_ns"]
    require(HOUR <= elapsed <= HOUR + 30 * SECOND, "incomplete or overlong run")
    require(result["host_ns"] >= max(host, HOUR) and result["host_ns"] - host < 5 * SECOND,
            "incomplete host duration")
    wall = datetime.fromisoformat(result["finished"]) - datetime.fromisoformat(result["started"])
    require(abs(wall.total_seconds() - result["host_ns"] / SECOND) < 5, "wall clock mismatch")
    require((cycles, elapsed, worst) == (result["cycles"], result["elapsed_ns"], result["worst_cycle_ns"]),
            "final totals differ from trace")
    require(memory and (memory[0], max(memory)) == (result["initial_rss_kib"], result["peak_rss_kib"]),
            "reported RSS differs from trace")
    require(max(memory) - memory[0] <= GROWTH_LIMIT_KIB, "excess RSS growth")
    return cycles


def verify(root, run, commit):
    require(re.fullmatch("[0-9a-f]{40}", commit) and run.isdigit(), "use the full CI commit and run ID")
    subprocess.run(["git", "diff", "--exit-code", "--quiet", commit, "--", "soak/run.py",
                    "soak/worker.blood", ".github/workflows/soak.yml"], cwd=ROOT, check=True)
    subprocess.run(["git", "diff", "--exit-code", "--quiet", PIN, "--", "packages",
                    "example", "ark30", "native", "soak/transition.json",
                    "soak/authority_tests.blood"], cwd=ROOT, check=True)
    targets = json.loads((ROOT / "packages/manifest.json").read_bytes())["targets"]
    require(set(targets) == {"linux-x86_64", "linux-arm64", "macos-arm64"}, "missing platform")
    fixtures = {f"example/fixtures/{name}": digest((ROOT / "example/fixtures" / name).read_bytes())
                for name in FIXTURES}
    fixtures["example/fixtures/transition.json"] = digest((ROOT / "soak/transition.json").read_bytes())
    registry = json.loads((ROOT / "native/upstream.json").read_bytes())
    lock_hash = digest((ROOT / "native/Cargo.lock").read_bytes())
    cases = trials((ROOT / "example/fixtures/openssl-v1.json").read_bytes())
    case_hash = digest(json.dumps(cases, separators=(",", ":")).encode())
    attempts = set()
    total = 0
    for label, target in targets.items():
        folder = root / f"soak-0.4.0-{label}"
        inputs = json.loads((folder / "inputs.json").read_bytes())
        report = json.loads((folder / "result.json").read_bytes())
        require(all(report[k] == v for k, v in inputs.items()), f"{label} inputs changed")
        require(report["status"] == "pass" and report["seconds"] == 3600, "expected full hour")
        require(report["workers"] == len(report["results"]) == WORKERS == 2, "missing worker")
        require(report["run_id"] == run and report["platform"] == label, "unexpected run or target")
        attempts.add(report["attempt"])
        require(report["package_commit"] == PIN and report["harness_commit"] == commit and
                report["harness_dirty"] is False, "wrong revision")
        require(report["negative_control"] == "assertion_failed in example.proofs", "missing negative control")
        require(report["blood"].split()[:2] == ["blood", "0.0.25"], "wrong toolchain")
        require(report["registry"] == registry and report["cargo_lock_sha256"] == lock_hash and
                digest((ROOT / "packages" / label / "Cargo.lock").read_bytes()) == lock_hash,
                "wrong registry release or lock")
        require(report["fixture_sha256"] == fixtures and report["cases_sha256"] == case_hash,
                "wrong test vectors")
        require(report["library_sha256"] == target["library_sha256"] ==
                digest((ROOT / "packages" / label / "lib" / LIB).read_bytes()), "wrong native library")
        workers = report["results"]
        require(abs((datetime.fromisoformat(workers[0]["started"]) -
                     datetime.fromisoformat(workers[1]["started"])).total_seconds()) < 5, "not concurrent")
        cycles = sum(check_worker(folder, r, i) for i, r in enumerate(workers, 1))
        require(cycles == report["cycles"], "cycle count mismatch")
        total += cycles
        print(f"{label}  {cycles:,} cycles  {max(r['peak_rss_kib'] for r in workers):,} KiB peak sampled RSS")
    require(len(attempts) == 1 and next(iter(attempts)).isdigit(), "mixed or missing run attempts")
    # Fixed number of public API calls in each completed iteration of worker.blood.
    print(f"{total:,} complete cycles  {total * 104:,} calls  {total * 22:,} expected successes  "
          f"{total * 82:,} expected errors")
    return total


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--run", required=True)
    parser.add_argument("--commit", required=True)
    args = parser.parse_args()
    verify(args.directory, args.run, args.commit)
