# ARK-30 for Blood

[![Native Blood kits](https://github.com/hashgraph-online/ark-30-blood/actions/workflows/native.yml/badge.svg?branch=main)](https://github.com/hashgraph-online/ark-30-blood/actions/workflows/native.yml)
[![ARK-30 Adaptive 0.4.0](https://img.shields.io/badge/ARK--30_Adaptive-0.4.0-292929?logo=rust&logoColor=white)](https://crates.io/crates/hol-ark30-adaptive/0.4.0)
[![Blood 0.0.25](https://img.shields.io/badge/Blood-0.0.25-b3233b)](https://github.com/anomalyco/blood/releases/tag/v0.0.25)
[![One-hour soak passed on three targets](https://img.shields.io/badge/1h_soak-3_targets_passed-147d64)](soak/RESULTS.md)
[![GitHub Stars](https://img.shields.io/github/stars/hashgraph-online/ark-30-blood?style=social)](https://github.com/hashgraph-online/ark-30-blood/stargazers)

| ![HOL](https://hol.org/brand/Logo_Whole_Dark.png) | **Verify exactly what a person approved.** The `ark30` package brings ARK-30 Adaptive to Blood. Check classical, hybrid and post-quantum proofs locally. Present an action for consent or let an assistant look up a prior decision.<br><br>[Run the demo](#run-the-demo)<br>[Install in a Blood project](#install-in-a-blood-project)<br>[Connect an AI assistant](onboarding/README.md)<br>[Read the native build review](REVIEW.md) |
| :--- | :--- |

Suppose an agent asks whether a maintainer approved revision 1 of a preview job. The verifier checks the receipt against the exact revision, tenant, approver and other terms your app expects. Change the revision to 2 and the same receipt fails. Even a valid receipt leaves delivery unknown.

[Quickstart](#run-the-demo) · [Platforms](#install-in-a-blood-project) · [Blood API](#verify-a-receipt-in-blood) · [AI tools](#connect-an-ai-assistant) · [Validation](#validation) · [Development](#development) · [License](#license)

## Run the demo

Install [Blood 0.0.25](https://github.com/anomalyco/blood/releases/tag/v0.0.25), Clang 16 or newer, Git and Python 3.11+. Use Apple Silicon or glibc Linux on ARM64 or x86-64. The demo runs offline after cloning, with synthetic records and a bundled native library. It needs no account, wallet, model key or Rust installation.

```sh
git clone https://github.com/hashgraph-online/ark-30-blood.git
cd ark-30-blood
python3 -B tools/ark30.py demo
```

On Apple Silicon the [demo](onboarding/demo/main.blood) prints the following after checking the library, compiling the app and running its native tests.

```text
Native checks passed on macos-arm64. Synthetic inputs only.
  history    historical
  proof      proof-candidate
  review     awaiting-consent
  changed    rejected
No signature requested. No decision committed. Delivery unknown.
```

Add `--out ../ark30-demo` to keep a new workspace you can edit. Add `--json` for a machine-readable result.

> [!IMPORTANT]
> Use synthetic inputs for evaluation. [Blood 0.0.25 is pre-alpha](https://github.com/anomalyco/blood/releases/tag/v0.0.25). The package calls native code in your process. Review the [FFI boundary](ark30/bridge.blood), [build evidence](REVIEW.md) and [rights notice](LICENSE) before use.

## Install in a Blood project

From the ARK-30 checkout, run `python3 -B tools/ark30.py plan` on the target machine. It prints one command without changing any files. Review it, then run it in the Blood package that will use `ark30`.

**Prefer a direct install?** Choose one command below. Each pins the same [reviewed commit](https://github.com/hashgraph-online/ark-30-blood/tree/59ec4a406205db22c91c53029e37a310d7d506f1/packages) and a platform-specific static library. The helper lives on `main`, so the library pin stays the same when the helper changes.

**macOS ARM64**

```sh
blood pkg add github:hashgraph-online/ark-30-blood@59ec4a406205db22c91c53029e37a310d7d506f1 --path packages/macos-arm64 --name ark30 --allow-ffi
```

**Linux ARM64 · glibc**

```sh
blood pkg add github:hashgraph-online/ark-30-blood@59ec4a406205db22c91c53029e37a310d7d506f1 --path packages/linux-arm64 --name ark30 --allow-ffi
```

**Linux x86-64 · glibc**

```sh
blood pkg add github:hashgraph-online/ark-30-blood@59ec4a406205db22c91c53029e37a310d7d506f1 --path packages/linux-x86_64 --name ark30 --allow-ffi
```

Confirm the dependency and keep `package.blood` and `package.lock` together in version control.

```sh
blood pkg info ark30 --frozen --json
blood pkg fetch --offline
blood check --frozen
```

The [manifest](ark30/package.blood) declares no Blood host capabilities. Granting `--allow-ffi` still lets the native library run with your application's privileges. Check that the locked package path matches the target in the [native library manifest](packages/manifest.json).

<details>
<summary><strong>Troubleshoot an installation</strong></summary>

Run `python3 -B tools/ark30.py doctor ../my-app --json` from this checkout, replacing `../my-app` with the directory containing your app's `package.blood`.

| Diagnostic | What to check |
| --- | --- |
| `wrong-blood` or `missing-blood` | Run `blood --version`. Put Blood 0.0.25 on your path. |
| `unsupported-host` | Check the CPU architecture and Linux C library. The Linux packages require glibc. |
| `wrong-package` or `wrong-grants` | Compare `blood pkg info ark30 --frozen --json` with the output of `plan`. Review the revision and grants before changing the lock. |
| `uncached` | In the app directory, run `blood pkg fetch`, then retry offline. |
| `cache-mismatch` or `kit-mismatch` | Stop before running native code. Compare the package with the [reviewed digests](packages/manifest.json) in a trusted checkout. |

</details>

## Verify a receipt in Blood

Pass the original evidence bytes, a separately authenticated receipt, the trusted genesis pin and the complete action your application expected.

```blood
pub fn check_history(
    evidence: [u8], receipt: [u8], genesis_pin: str, expected: ark30.ExpectedAction,
) -> ark30.HistoricalApproval needs { ark30.Native } fails { ark30.Error } {
    ark30.verify_receipt(evidence, receipt, genesis_pin, expected)?
}
```

Provide `ark30.Native` at the application root. The [complete example](example/main.blood) checks a file, changes one byte and confirms that verification fails. Blood's SHA-256 implementation is used only for the example file. The native Rust library performs the ARK-30 checks.

| Blood call | What your application supplies | What success means |
| --- | --- | --- |
| [`verify_receipt`](ark30/verify.blood) | Authenticated receipt, genesis pin, expected action and submitted evidence | A prior approval matches. Delivery is unknown. |
| [`verify_proof`](ark30/verify.blood) | Signed proof, current checkpoint and pin, operation, exact payload, required profile and trusted time | A candidate checkpoint is available. It remains uncommitted. |
| [`review_action`](ark30/wallet.blood) | Prepared action, current checkpoint and pin, expected terms and trusted time | The verified display is ready for human review. |
| [`review_and_sign`](ark30/wallet.blood) | The same review inputs and a trusted `ark30.Wallet` | After explicit consent, the wallet signs and the verifier returns a proof for the authority. |

**Only the authority can accept an action.** It must check current policy and state and atomically record acceptance before execution. On an uncertain response, recover by the original request ID. A historical receipt or candidate checkpoint must never launch a job. Keep private keys in the wallet and obtain pins, expected terms, time and current state independently of incoming documents.

## Connect an AI assistant

Once your app has the pinned Git dependency, run these commands from the ARK-30 checkout. The example assumes your app lives in the adjacent `my-app` directory.

```sh
python3 -B tools/ark30.py doctor ../my-app
python3 -B tools/ark30.py attach ../my-app --skill
```

`doctor` checks the source, target, revision, FFI grant, cached package bytes and frozen build inputs. `attach` adds [`ark30agent`](onboarding/ark30agent/agent.blood), checks that Blood can resolve it and refuses conflicting files. Omit `--skill` to skip the optional [coding skill](.agents/skills/ark30-blood/SKILL.md).

Expose one tool, `ark30_lookup_receipt`. The model can submit only a [request ID](onboarding/lookup-receipt.schema.json), such as `{"requestId":"req-814"}`. Your app authenticates the caller and scopes the lookup to their tenant before returning a record. The [response](onboarding/status.schema.json) for the demo contains only these fields.

```json
{"status":"historical","canExecute":false,"committed":false,"delivery":"unknown"}
```

The host supplies the record service and tool transport. Keep signing, state changes and execution out of model permissions. To try the coding skill, ask your agent to do the following.

> Use $ark30-blood to check our installation. Wire receipt lookup to our authenticated store. Test a valid request, an inaccessible request and a changed revision. Show me the frozen test results.

[Integration walkthrough](onboarding/README.md) · [Agent instructions](AGENTS.md) · [Example store](onboarding/demo/main.blood) · [Adapter tests](onboarding/demo/agent_tests.blood)

## Validation

The [one-hour run](soak/RESULTS.md) on 28 December 2026 exercised all six profiles, including hybrid and post-quantum signatures. Two workers ran concurrently on each machine. All **32,557,512 API calls** produced the expected result, including **25,670,346 expected errors**.

| Target | Completed cycles | API calls | Unexpected results |
| --- | ---: | ---: | ---: |
| macOS ARM64 | 125,884 | 13,091,936 | 0 |
| Linux ARM64 | 98,470 | 10,240,880 | 0 |
| Linux x86-64 | 88,699 | 9,224,696 | 0 |

The workload covered a Root-authorized policy upgrade followed by a Hybrid Standard approval, replay against advanced state, expiry, profile downgrade, altered signatures and wallet refusal. The [onboarding checks](https://github.com/hashgraph-online/ark-30-blood/actions/runs/52392444148) ran separately on all three targets.

These are regression tests with synthetic inputs. They do not establish cryptographic strength, validate a live authority or replace an independent audit.

<details>
<summary><strong>Recheck the six saved worker traces or run a fresh soak</strong></summary>

From a full clone, verify the [recorded evidence](soak/evidence/52375743975/) offline.

```sh
python3 -B soak/check.py soak/evidence/52375743975 --run 52375743975 --commit 5293aa69edb867dbc9e67091e92bf83538c5cb71
```

For a fresh hour on the local target, use a new output directory. The [soak guide](SOAK.md) explains the cases, watchdogs, memory limits and native diagnostics.

```sh
python3 -B soak/run.py --out out/hour
```

</details>

## Development

The [Rust bridge](native/src/lib.rs) pins [`hol-ark30-adaptive =0.4.0`](https://crates.io/crates/hol-ark30-adaptive/0.4.0) from crates.io with default features disabled and only `app` enabled. The [registry record](native/upstream.json), [Cargo lock](native/Cargo.lock) and [SHA-256 manifest](packages/manifest.json) identify the source and binaries.

<details>
<summary><strong>Build and test from a clean clone</strong></summary>

Use the demo prerequisites plus Rust 1.88.0. Run from the repository root.

```sh
rustup toolchain install 1.88.0 --profile minimal --component rustfmt,clippy
cargo +1.88.0 fetch --locked --manifest-path native/Cargo.toml
python3 -B package.py
python3 -B test_install.py --reviewed
python3 -B -m unittest discover -s tools -v
```

After the dependency fetch, packaging runs offline. It tests the Rust bridge, Blood workspace, extracted kit and a fresh consumer. It writes a local library under `ark30/lib` and a ZIP with checksums under `out/`. The reviewed libraries under `packages/` stay unchanged.

To run an extracted kit, verify the [inner ZIP digest](REVIEW.md#native-packages), then run `blood test --engine native --frozen` and `blood run example.main --frozen` from its root. The [original kit guide](KIT.md) retains the private evaluation wording used when the archives were reviewed.

</details>

[Blood resources](https://hol.org/blood-lang) · [Build review](REVIEW.md) · [Package manifest](ark30/package.blood) · [Report an issue](https://github.com/hashgraph-online/ark-30-blood/issues)

## License

HOL reserves all rights to its SDK code under the [rights notice](LICENSE). Public access to this repository grants no public license to that code. Third-party components retain their own licenses. See [NOTICE](NOTICE) and [LICENSE-APACHE](LICENSE-APACHE).
