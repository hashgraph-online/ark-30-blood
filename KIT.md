# ARK-30 Adaptive 0.4.0 for Blood

**Private native evaluation for BUILD_TARGET.** Use synthetic inputs only. No public distribution, production approval or key custody. The Blood toolchain is early pre-alpha. The example uses its unaudited SHA-256 implementation for a disposable file. All ARK-30 checks use the bundled native Rust verifier.

The native library links [hol-ark30-adaptive 0.4.0](https://crates.io/crates/hol-ark30-adaptive/0.4.0) from crates.io with the `app` feature. The exact package checksum and transitive dependencies are recorded in `ark30/Cargo.lock`.

## Run the example

Use the matching [Blood 0.0.25 release](https://github.com/anomalyco/blood/releases/tag/v0.0.25) and Clang 16 or newer. Linux kits target glibc. Confirm the ZIP digest through a trusted channel. From the unpacked `ark-30-blood-0.4.0-BUILD_TARGET` folder run these commands.

```sh
shasum -a 256 -c SHA256SUMS  # or sha256sum -c SHA256SUMS on Linux
blood check --frozen
blood test --engine native --frozen
blood run example.main --frozen
```

Expect eight tests to pass. The example verifies `job-814` under policy 1 and rejects a changed copy of the file. Delivery stays unknown. The example never starts a host, queues a job or sends data. No Rust, Node or npm installation is needed to run this kit.

## Use the library

Keep the whole `ark30` directory, including `lib/libark30_blood_040.a`. This archive is platform specific. Add `ark30` as a member of your Blood workspace next to your application. See [the workspace](workspace.blood), [consumer manifest](example/package.blood) and [complete example](example/main.blood). Grant the direct dependency FFI access explicitly.

```blood
Dep { name: "ark30", source: .Path { path: "../ark30" }, caps: [], allow_ffi: true }
```

Run `blood pkg lock --offline` in the workspace after changing dependencies. Blood resolves qualified names without imports. At your application root, provide `ark30.Native`. Each operation can fail with `ark30.Error`.

```blood
pub fn history(
    evidence: [u8], receipt: [u8], pin: str, action: ark30.ExpectedAction,
) -> ark30.HistoricalApproval needs { ark30.Native } fails { ark30.Error } {
    ark30.verify_receipt(evidence, receipt, pin, action)?
}
```

| Call | Trust inputs and outcome |
| --- | --- |
| `verify_receipt` | Use original evidence bytes, a separately authenticated receipt, an independent genesis pin in hex and the complete expected record. Success confirms history only. |
| `verify_proof` | Provide the current authenticated checkpoint, its pin, expected operation, payload bytes and profile, and trusted Unix seconds. The returned checkpoint is a candidate. `committed` is false. |
| `review_action` | Verify the prepared review against independently trusted current state, terms and time. Returns a display for inspection. |
| `review_and_sign` | Also provide an `ark30.Wallet` layer. The call verifies the review again, requests explicit consent, checks each external signature and returns an opaque proof for the host. |

Keep all signed documents as original bytes. Numeric fields and revision use decimal strings. Use `u64` for the trusted clock. See [the action and profile types](ark30/verify.blood). For custom schemas pass the registered definition in `ExpectedAction.spec` with each field kind as complete Adaptive JSON text. Version 1 of `preview.queue` and `invoice.approve` has built-in definitions. Obtain schemas from a trusted catalog.

Your [wallet implementation](ark30/wallet.blood) must display the full action including identity, policy, environment, fields, units, expiry, slots and effect. Return true only after affirmative confirmation. Select the enrolled key by slot fingerprint. For Ed25519 sign the exact message bytes. For secp256k1 use Keccak-256 of those bytes with compact low-S encoding. Return 64 bytes. The digest on the display is for comparison. Never pass a private key to the package. The [test layer](example/wallet_tests.blood) returns prerecorded signatures for the bundled synthetic messages only.

The authority still owns current policy, authentication, cancellation, atomic acceptance, retry and delivery. Submit the proof to that host and recover an uncertain response by the same request ID. Never trigger an effect from a historical receipt or candidate checkpoint.

## Limits

Evidence is limited to 8 MiB, each other document and the metadata envelope to 256 KiB, and proof payloads to 16 KiB. Stop on `Rejected`, `TooLarge`, `Unavailable`, `Refused` or `SignerFailed`. Avoid logging keys, documents and signing messages. Use a new review after failure or refusal. Keep the existing host and client available for rollback.

The native archive runs in-process. The Blood capability list does not sandbox it. Inspect [the manifest](ark30/package.blood), [FFI boundary](ark30/bridge.blood), [dependency lock](ark30/Cargo.lock) and [rights notice](ark30/LICENSE) before use. Checksums show consistency only. This prototype has no independent audit.
