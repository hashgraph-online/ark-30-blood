# ARK-30 for Blood

**Private evaluation of Adaptive 0.4.0 with Blood 0.0.25.** Verify a historical receipt or signed proof offline, or ask a wallet to sign a reviewed action. Use synthetic inputs only. The package is `ark30` in Blood and the source repository is [ark-30-blood](https://github.com/hashgraph-online/ark-30-blood).

## Try a native kit

Select the matching macOS arm64, Linux arm64 or Linux x86-64 kit in the [private build runs](https://github.com/hashgraph-online/ark-30-blood/actions/workflows/native.yml). Linux targets use glibc. After downloading the workflow artifact, check the inner ZIP against its SHA-256 record. Unpack the ZIP and run the following from its root with [Blood 0.0.25](https://github.com/anomalyco/blood/releases/tag/v0.0.25) and Clang 16 or newer.

```sh
blood test --engine native --frozen
blood run example.main --frozen
```

The [example](example/main.blood) checks a file against a historical approval for `job-814`, then changes one byte and expects rejection. Delivery stays unknown. No service, wallet, JavaScript runtime or Rust toolchain is needed to run a kit. Test signatures are prerecorded.

## Build from a clean clone

The source tree contains the verifier snapshot and all synthetic fixtures. The source build stage produces the platform-specific static library. A fresh source clone needs this stage before linking. Use Python 3.11+, Git, Rust 1.88.0, Clang and the pinned Blood release. Run from the repository root.

```sh
rustup toolchain install 1.88.0 --profile minimal --component rustfmt,clippy
cargo +1.88.0 fetch --locked --manifest-path native/Cargo.toml
python3 -B package.py
```

The packaging command runs offline after toolchain setup and Cargo fetch. It checks the Rust source snapshot and target, runs Rust and Blood suites, installs into an independent consumer from a temporary local Git repository and tests the extracted kit. The result is a ZIP and checksum under `out/`. Use `--out another-folder` to retain a previous build. For development, `python3 -B build.py --check` builds the archive and runs the workspace checks.

## Interface and trust

Read the [consumer guide](KIT.md), [manifest](ark30/package.blood) and [wallet contract](ark30/wallet.blood). With the library in a sibling workspace directory, grant the one native dependency explicitly.

```blood
Dep { name: "ark30", source: .Path { path: "../ark30" }, caps: [], allow_ffi: true }
```

The library links one native entry point. Blood's empty host capability list does not sandbox native code. The application must authenticate the receipt, pins, current checkpoint, expected terms and clock independently. Only the authority can commit, reject replay or report delivery. No private keys cross the verifier boundary. All use remains subject to the [rights notice](LICENSE). Upstream describes Blood as pre-alpha. Its unaudited SHA-256 implementation appears only in the synthetic example.

The [pinned Rust sources](native/upstream.json) were selected from the Adaptive 0.4.0 RC2 verifier. They include the public verification parts of the 0.3.0 compatibility code and the native form of the portable request handlers. The native Cargo lock retains the portable dependencies. Fresh builds use the checked-in verification code and need no access to other private repositories. A change to the snapshot requires an explicit source and compatibility review.
