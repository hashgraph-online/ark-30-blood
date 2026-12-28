# Native build review for ARK-30 Adaptive 0.4.0

**28 December 2026 · Native package evaluation.** The [reviewed packages](https://github.com/hashgraph-online/ark-30-blood/tree/59ec4a406205db22c91c53029e37a310d7d506f1/packages) use the [published Rust crate](https://crates.io/crates/hol-ark30-adaptive/0.4.0). This engineering review grants no production or distribution approval.

## Dependency identity

The [manifest](native/Cargo.toml) pins the registry dependency to exactly `=0.4.0`, turns off defaults and selects only `app`. The [build](build.py) checks the lock, crates.io source, resolved version and features against the [registry record](native/upstream.json). The SHA-256 of the downloaded crate and its Cargo checksum both equal `f2297159f778b22a0f17f118df829199b3ce5082a3b450f01fc7f1637198d5d4`. Cargo resolves the upstream provider without any path or patch override. The Blood interface and the C ABI stay the same.

The upstream crate includes host and issuance code and pulls in the upstream keystore dependency. The Blood boundary exposes proof and historical receipt verification, action review and wallet-assisted proof completion. Applications provide the wallet and the authority. No signing keys cross the bridge. The synthetic host example is a separate build target.

## Native packages

The [candidate build](https://github.com/hashgraph-online/ark-30-blood/actions/runs/52374636800) used Rust 1.88.0 and Blood 0.0.25. Native jobs ran on actual target machines. Each ZIP contained exactly 26 expected files. The review matched every file against the source and fixtures, checked every object format and architecture, and compared the native hashes and recomputed ZIP digests to the build logs. A separate local macOS build produced the same inner ZIP digest.

| Native job | Runner | Objects checked | ZIP bytes |
| --- | --- | ---: | ---: |
| [macOS ARM64](https://github.com/hashgraph-online/ark-30-blood/actions/runs/52374636800/job/161999412757) | macos-15 | 359 | 2,100,717 |
| [Linux ARM64](https://github.com/hashgraph-online/ark-30-blood/actions/runs/52374636800/job/161999412045) | ubuntu-24.04-arm | 391 | 2,196,205 |
| [Linux x86-64](https://github.com/hashgraph-online/ark-30-blood/actions/runs/52374636800/job/161999412655) | ubuntu-24.04 | 293 | 2,292,836 |

The [package manifest](packages/manifest.json) identifies the source revision, job and artifact IDs, exact Cargo lock and each inner ZIP and static library digest. Each package contains the same lock. Verify a downloaded inner kit against its corresponding digest. For example, from a checkout of the matching revision, use the following command for macOS.

```sh
python3 -B review.py ark-30-blood-0.4.0-macos-arm64.zip macos-arm64 7f81cf0299c0049c8468c35caffcc21008c559bed664b5935845a8545bf17797
```

## Checks

- The [committed-package run](https://github.com/hashgraph-online/ark-30-blood/actions/runs/52375724497) rebuilt all three kits with identical library and inner ZIP hashes. A fresh Mac consumer installed the pinned package over HTTPS while the repository was private, fetched offline and passed eight release tests. The [one-hour results](soak/RESULTS.md) cover all three targets.
- The [onboarding run](https://github.com/hashgraph-online/ark-30-blood/actions/runs/52392444148) exercised ten setup tests and the [read-only Blood demo](onboarding/README.md) on all three platforms. These checks are separate from the timed workload.
- During the earlier snapshot evaluation the local macOS AddressSanitizer runtime timed out even on a standalone C control. The sanitizer results used here come from the clean hosted machines. All three ran the registry-backed consumer successfully.
- Two Rust ABI tests, two archive review tests, eight optimized Blood workspace tests, eight extracted-kit tests and eight consumer tests passed on each runner. Rustfmt, Clippy with warnings denied and Blood lint passed. The native diagnostics also ran all eight consumer tests separately under AddressSanitizer, UndefinedBehaviorSanitizer and both allocator guard modes. The Rust archive itself stays prebuilt.
- The published crate passed 23 additional tests on macOS ARM64 covering the application host, migration, dual-key compatibility and portable verification. The supplemental upstream run used its own lockfile and Rust 1.89.0 for the optional SQLite test dependency. The Blood build does not enable SQLite or the CLI.
- Cargo Audit scanned 105 dependencies with the updated registry index and [RustSec database](https://github.com/RustSec/advisory-db/tree/9cf119a0fb78a6366f6b65fe71e6a8bdee3d52e8) containing 1,695 advisories. It exited successfully with warnings denied. Its scope is the Cargo lock.
- See [the soak guide](SOAK.md) for the repeated proof, wallet, history and Root upgrade checks. The [Blood bridge](ark30/bridge.blood) calls [one native entry point](native/src/lib.rs) with bounded, disjoint buffers. The Rust code retains no borrowed pointers. The ABI tests cover invalid framing and all-or-nothing output.

## Limits and maintenance

These checks use disposable data. The application owns independent trust inputs, consent, key custody, the atomic commit, authenticated retries and delivery. FFI runs in process. Keep the [consumer requirements](KIT.md) in effect. No public tag, registry submission or deployment was made.

For a replacement, run the native workflow manually in candidate mode on a review branch. Compare the new artifacts against the build logs and source, then update the three libraries and lockfiles together. The normal native workflow verifies the committed package set. Repeat the one-hour run for each replacement. The previous pin remains in Git history for comparison.
