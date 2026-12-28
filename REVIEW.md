# Native build review for ARK-30 Adaptive 0.4.0

**28 December 2026 · Private evaluation only.** The package is available at [`f7b73be`](https://github.com/hashgraph-online/ark-30-blood/tree/f7b73be966535629e0e95452c28b60736fbc66a7/packages). The native build, compatibility and package checks passed on all three targets. This engineering review provides no independent audit, redistribution clearance or production approval.

## Verified builds

The [first complete build](https://github.com/hashgraph-online/ark-30-blood/actions/runs/52360920417) produced the reviewed files. The [installation run](https://github.com/hashgraph-online/ark-30-blood/actions/runs/52361818768) rebuilt the same ZIPs with identical SHA-256 values and then installed each checked-in package in a separate project. Both runs used Blood 0.0.25 and Rust 1.88.0. Linux runners used glibc and Ubuntu Clang 18.1.3. The Mac used Apple Clang 17.

| Package and verification job | Runner | Archive members checked | ZIP bytes |
| --- | --- | ---: | ---: |
| [macOS ARM64](https://github.com/hashgraph-online/ark-30-blood/actions/runs/52361818768/job/161955443051) | macos-15 | 359 | 2,096,506 |
| [Linux ARM64](https://github.com/hashgraph-online/ark-30-blood/actions/runs/52361818768/job/161955443564) | ubuntu-24.04-arm | 391 | 2,190,546 |
| [Linux x86-64](https://github.com/hashgraph-online/ark-30-blood/actions/runs/52361818768/job/161955443554) | ubuntu-24.04 | 293 | 2,289,939 |

Use the [manifest](packages/manifest.json) for the exact source commit, artifact IDs, ZIP hashes and static library hashes. ZIP hashes refer to the inner kit. To verify a downloaded Mac kit from a checkout of the package revision, run the following. For Linux, substitute the platform, file and corresponding hash.

```sh
python3 -B review.py ark-30-blood-0.4.0-macos-arm64.zip macos-arm64 0d03f77ff86bd18312f9ef75edd45ba61c5ec38822da059b849cd53e5a87f46d
```

The three archives were downloaded and checked against their build logs. Each ZIP contained exactly 26 expected files. The check compared the contents to the source and fixtures, inspected every native object's format and architecture, and recomputed the checksums. The [package installer test](test_install.py) also verifies the committed library digest, object count, source and notices before installation. Native jobs exercised actual target machines without cross-compilation. A separate macOS consumer installed the package over authenticated GitHub HTTPS using the command in the [README](README.md).

## Checks and findings

- Four Rust unit tests, two archive review tests, eight optimized Blood tests and eight tests from the extracted kit passed per target. Both the temporary Git consumer and the committed-package consumer passed six integration tests per target. The examples verified the expected receipt, rejected a changed file and dispatched no job.
- All six signing profiles returned the reference checkpoint and both account orders produced valid proofs using prerecorded signatures. Changed expectations, stale inputs, replay against successor state, duplicate receipt keys, wrong pins, invalid signatures, refusal, expiry during confirmation and oversized inputs were rejected.
- Rustfmt, Clippy with warnings denied and Blood lint passed. Cargo Audit 0.22.2 scanned the 85 locked dependencies with the registry index and [RustSec snapshot](https://github.com/RustSec/advisory-db/tree/9cf119a0fb78a6366f6b65fe71e6a8bdee3d52e8) and reported no findings. This check covers the dependency lock, not Blood or the system toolchain.
- The first hosted Mac attempt stopped because the same home path appears in Rust's shipped compiler builtins. All 143 affected objects were byte-identical to objects in the pinned toolchain. The [build check](build.py) now recognizes only exact toolchain object digests for this case and still refuses a checkout path. The regression tests reject altered objects, mixed architectures and truncated archives.
- The [Blood entry point](ark30/bridge.blood) passes one bounded frame and a separate result buffer to the [Rust boundary](native/src/lib.rs). The native call retains no pointers. It rejects invalid framing and avoids partial output on insufficient capacity. Callers must provide live, disjoint buffers. FFI runs in process and requires explicit trust. The example dynamically links the system runtime on macOS and the GNU C and GCC runtime libraries on Linux.

## Scope and maintenance

The [verifier snapshot](native/upstream.json) uses the public portions of Adaptive 0.4.0 RC2. The original 120 build input digests matched before extraction. The port selected the same Rust request handlers, verifier and validation code, localized include paths and removed trailing blank lines from two generated modules. The original host, custody and issuer stay outside this repository. All supported clients share one verifier implementation.

Keep the pin until a replacement is built and reviewed. A new candidate must pass the same target and consumer tests. Retain its hashes, update all package folders together, and verify the new revision before changing consumer pins. Use the prior known-good client for rollback. No policy or database migration is part of this change.

Testing used disposable fixtures. A live signer, user consent interface and authoritative retry or cancellation flow still require integration review. Blood is [early pre-alpha](https://github.com/anomalyco/blood/releases/tag/v0.0.25). No public tag, registry submission, deployment or third-party authorization was made.
