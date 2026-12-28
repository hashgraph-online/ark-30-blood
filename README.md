# ARK-30 for Blood

**Private evaluation of Adaptive 0.4.0 with Blood 0.0.25.** Verify a historical receipt or signed proof offline, or ask a wallet to sign a reviewed action. Use synthetic inputs only. The package is `ark30` in Blood and the source repository is [ark-30-blood](https://github.com/hashgraph-online/ark-30-blood).

## Install the reviewed package

Use [Blood 0.0.25](https://github.com/anomalyco/blood/releases/tag/v0.0.25), a native Clang toolchain and Git access to this private repository. Run the matching command from your Blood project. Keep the resulting `package.lock` in version control.

**macOS ARM64**

```sh
blood pkg add github:hashgraph-online/ark-30-blood@f7b73be966535629e0e95452c28b60736fbc66a7 --path packages/macos-arm64 --name ark30 --allow-ffi
```

**Linux ARM64**

```sh
blood pkg add github:hashgraph-online/ark-30-blood@f7b73be966535629e0e95452c28b60736fbc66a7 --path packages/linux-arm64 --name ark30 --allow-ffi
```

**Linux x86-64**

```sh
blood pkg add github:hashgraph-online/ark-30-blood@f7b73be966535629e0e95452c28b60736fbc66a7 --path packages/linux-x86_64 --name ark30 --allow-ffi
```

The package folders contain the reviewed native static libraries. No Cargo build is required to use them. Choose the correct architecture when creating the lock. The Linux kits target glibc. See the [review and build evidence](REVIEW.md) and [SHA-256 manifest](packages/manifest.json).

```blood
pub fn check_history(
    evidence: [u8], receipt: [u8], pin: str, expected: ark30.ExpectedAction,
) -> ark30.HistoricalApproval needs { ark30.Native } fails { ark30.Error } {
    ark30.verify_receipt(evidence, receipt, pin, expected)?
}
```

Provide `ark30.Native` at the application root, as in the [example](example/main.blood). Never dispatch a new job on the strength of a historical receipt.

## Try a native kit

Select the matching macOS arm64, Linux arm64 or Linux x86-64 kit in the [private build runs](https://github.com/hashgraph-online/ark-30-blood/actions/workflows/native.yml). Linux targets use glibc. After downloading the workflow artifact, check the inner ZIP against its SHA-256 record. Unpack the ZIP and run the following from its root with [Blood 0.0.25](https://github.com/anomalyco/blood/releases/tag/v0.0.25) and Clang 16 or newer.

```sh
blood test --engine native --frozen
blood run example.main --frozen
```

The [example](example/main.blood) checks a file against a historical approval for `job-814`, then changes one byte and expects rejection. Delivery stays unknown. No service, wallet, JavaScript runtime or Rust toolchain is needed to run a kit. Test signatures are prerecorded.

## Build from a clean clone

The source tree contains the verifier snapshot and all synthetic fixtures. A source build produces a local static library in `ark30/lib` and leaves the reviewed copies in `packages/` alone. Use Python 3.11+, Git, Rust 1.88.0, Clang and the pinned Blood release. Run from the repository root.

```sh
rustup toolchain install 1.88.0 --profile minimal --component rustfmt,clippy
cargo +1.88.0 fetch --locked --manifest-path native/Cargo.toml
python3 -B package.py
python3 -B test_install.py --reviewed
```

The packaging command runs offline after toolchain setup and Cargo fetch. It checks the Rust source snapshot and target, runs Rust and Blood suites, installs into an independent consumer from a temporary local Git repository and tests the extracted kit. The result is a ZIP and checksum under `out/`. Use `--out another-folder` to retain a previous build. For development, `python3 -B build.py --check` builds the archive and runs the workspace checks.

## Authority and post-quantum validation

See the [one-hour soak and policy-transition checks](SOAK.md). Run `python3 -B soak/run.py --out out/hour` against the pinned package on a supported host. For the shorter eight-test consumer suite with native diagnostics, run `python3 -B test_install.py --reviewed --diagnostics`. The latter exercises a Root-authorized policy change followed by a Hybrid Standard approval. Both commands use synthetic inputs.

## Interface and trust

Read the [consumer guide](KIT.md), [manifest](ark30/package.blood) and [wallet contract](ark30/wallet.blood). With the library in a sibling workspace directory, grant the one native dependency explicitly.

```blood
Dep { name: "ark30", source: .Path { path: "../ark30" }, caps: [], allow_ffi: true }
```

The library links one native entry point. Blood's empty host capability list does not sandbox native code. The application must authenticate the receipt, pins, current checkpoint, expected terms and clock independently. Only the authority can commit, reject replay or report delivery. No private keys cross the verifier boundary. All use remains subject to the [rights notice](LICENSE). Upstream describes Blood as pre-alpha. Its unaudited SHA-256 implementation appears only in the synthetic example.

The [pinned Rust sources](native/upstream.json) were selected from the Adaptive 0.4.0 RC2 verifier. They include the public verification parts of the 0.3.0 compatibility code and the native form of the portable request handlers. The native Cargo lock retains the portable dependencies. Fresh builds use the checked-in verification code and need no access to other private repositories. A change to the snapshot requires an explicit source and compatibility review.
