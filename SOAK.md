# ARK-30 0.4.0 in Blood

[Read the results and reproduce the evidence checks](soak/RESULTS.md) for the published Rust crate.

This suite tests the private [reviewed packages](packages/manifest.json) as a Blood application would install them. The [one-hour run](https://github.com/hashgraph-online/ark-30-blood/actions/workflows/soak.yml) is manual so an ordinary push does not consume an hour of hosted time on three runners. It uses read-only repository access. The worker receives synthetic fixtures and has no executor or live signer.

## Run locally

Use a full Git clone with Blood 0.0.25, Clang, Git, Python 3.11+ and `ps` on one of the three supported targets. The package pin is `59ec4a406205db22c91c53029e37a310d7d506f1`. Keep the package and fixture inputs at that revision. Use a new output directory for each run.

```sh
python3 -B soak/run.py --out out/hour
```

For a quick check, use `python3 -B soak/run.py --seconds 30 --out out/smoke`. A short run reports `smoke-pass`. The full matrix checker rejects short runs.

The driver checks the native archive hash, target architecture and installed file set. It creates a clean consumer and cache, runs `blood pkg add` against the local Git history with an explicit revision and FFI grant, verifies the lock, fetches offline and runs eight release tests. These include consent expiry and input-size boundaries. It then builds a native release executable. To confirm the assertions survive optimization, the driver puts one valid proof among expected rejections and requires the proof assertion to fire. It restores the original inputs before timing the workers.

## What a completed cycle means

Two separate processes run concurrently on each machine. Every process loads the same public inputs once and repeats the entire [Blood worker](soak/worker.blood) until at least 3,600 seconds of monotonic time have elapsed. Every iteration includes every case. Test timestamps come from frozen vectors, independently of the clock measuring the hour. No worker can restart and add its earlier time to a later attempt.

| Repeated checks per worker cycle | Expected successes | Expected errors |
| --- | ---: | ---: |
| Six proof profiles at issuance and one second before expiry | 12 | 0 |
| Replay at the predicted checkpoint, expiry, changed payload, other operation, other profile, other pin and other checkpoint, for each profile | 0 | 42 |
| One changed bit in each recorded signature component, tested separately | 0 | 11 |
| Historical approval plus changed receipt, duplicate field, changed evidence, other pin, tenant, approver, revision, profile and field | 1 | 9 |
| Both account orders with display, consent, signing and proof verification, then replay, refusal, stale review, wrong request, bad signature and wrong length | 6 | 12 |
| Hybrid approval and historical receipt after a Root upgrade, plus stale state, wrong pins, downgrades, replay and missing or altered history | 3 | 8 |
| **Total public API calls** | **22** | **82** |

Counts are derived from complete cycles. One cycle contains 104 public calls. The expected errors include 78 `Rejected`, two `Refused` and two `SignerFailed`. An unexpected success, an unexpected error or the wrong error category stops the worker. The counts exclude nested calls inside the wrapper, preflight checks and the deliberate negative control.

The [published profile definitions](https://docs.rs/hol-ark30-adaptive/0.4.0/ark30_adaptive/enum.Profile.html) and [OpenSSL vectors](example/fixtures/openssl-v1.json) cover Classical, Hybrid Standard, Hybrid Protected, Standard, Protected and Root. The 11 changed signatures comprise three Ed25519, two ML-DSA-65, three ML-DSA-87, two SLH-DSA-SHA2-192s and one SLH-DSA-SHA2-256s. The driver checks the frozen envelope headers before changing the first byte of one component. The wallet paths use Ed25519 and ECDSA-secp256k1 in both slot orders. They only release recorded signatures for the expected message. The verifier must reproduce the expected candidate checkpoint and leave it uncommitted. Historical approvals must keep delivery unknown.

## Time and resource checks

Each worker reports cumulative cycles, elapsed nanoseconds and worst cycle time roughly every ten seconds and at exit. The supervisor records its own monotonic clock, UTC start and finish, and resident memory in KiB. It checks successful exit and both elapsed times. The thresholds below are regression checks for this workload.

- Stop on 45 seconds without progress or a cycle of 30 seconds or longer.
- Reject a difference of five seconds or more between host and worker durations.
- Reject sampled resident memory over 512 MiB or growth over 64 MiB from the first sample. The final two seconds are exempt from sampling because the process exits immediately after its last report.

Each target writes `inputs.json`, two JSONL traces and, only after both workers pass, `result.json`. The [checker](soak/check.py) rechecks the installed library, fixture and generated vector hashes, run and commit identity, both trace digests, time, liveness, memory and totals. It expects the three extracted artifact directories together. The figures measure these repeated vectors on shared runners. Sampling can miss brief memory spikes. Independent processes do not exercise shared-memory thread races.

## Native diagnostics

Run `python3 -B test_install.py --reviewed --diagnostics` on a supported host with a working Clang sanitizer runtime. It runs the eight consumer tests in release mode under UndefinedBehaviorSanitizer, both Blood allocator guard modes and AddressSanitizer, separately. The driver disables cached test verdicts and treats sanitizer errors as failures. Instrumentation covers the Blood consumer. The reviewed Rust static library remains the same precompiled input. The separate instrumented runs do not contribute to the timed workload.

## Reference authority checks

Run `python3 -B test_install.py --reviewed` to execute eight consumer tests, including two [policy-transition tests](soak/authority_tests.blood). The [native workflow](.github/workflows/native.yml) runs both checks. The timed worker calls the same two functions once per cycle.

The [recorded fixture](soak/transition.json) comes from the [reference generator](soak/reference.rs) linked against the same [crates.io release](https://crates.io/crates/hol-ark30-adaptive/0.4.0) and Cargo lock as the Blood bridge. It enrolls disposable credentials, authorizes a policy upgrade using Root and separates the new operational and governance inventories. A maintainer approves a Hybrid Standard preview. The host rejects the proposer as governor and approver, accepts the maintainer, reopens at the saved position and returns the same receipt on exact retry. The public fixture retains no signing keys. To generate a new independent exchange, fetch the locked dependencies and use a new output file.

```sh
cargo +1.88.0 fetch --locked --manifest-path native/Cargo.toml
cargo +1.88.0 run --locked --offline --release --manifest-path native/Cargo.toml --example authority -- new-transition.json
```

Fresh enrollments and signatures change the bytes. Blood must reproduce the reference proof and candidate checkpoint byte for byte for that exchange. It must reject stale state, downgrade, replay, altered or missing governance history and the wrong trust pin. The active pin applies to the current proof. The genesis pin applies to historical verification. The host has its own authenticated retry path. The stateless verifier only recognizes replay if supplied the advanced checkpoint.

## Limits

This is repeatable regression and endurance evidence for the named versions and inputs. It gives no independent assessment of algorithm strength, production key custody, human consent, trusted time, unique durable commits or delivery. The application must authenticate its inputs and atomically advance the authoritative state. No test grants production or distribution approval. Keep the [consumer trust requirements](KIT.md) and [review limits](REVIEW.md) in effect.
