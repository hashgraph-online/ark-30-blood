# One-hour Blood validation of the crates.io build

**Passed on 28 December 2026.** Six native Blood processes completed at least 3,600 seconds each in [run 52375743975](https://github.com/hashgraph-online/ark-30-blood/actions/runs/52375743975), attempt 1. Two processes ran concurrently per machine. No worker stopped, restarted, accepted an expected rejection, rejected a positive case or returned an unexpected error category.

The library came from [package commit `59ec4a4`](https://github.com/hashgraph-online/ark-30-blood/tree/59ec4a406205db22c91c53029e37a310d7d506f1/packages). Each worker used Blood 0.0.25 and [hol-ark30-adaptive 0.4.0](https://crates.io/crates/hol-ark30-adaptive/0.4.0) with only the `app` feature. The [harness revision](https://github.com/hashgraph-online/ark-30-blood/tree/5293aa69edb867dbc9e67091e92bf83538c5cb71/soak) used the same Cargo lock across native targets. The [package manifest](../packages/manifest.json) records its digest and the three static library digests.

| Platform and job | Minimum worker time | Full cycles | API calls | Peak sampled RSS per worker | Worst cycle |
| --- | ---: | ---: | ---: | ---: | ---: |
| [macOS ARM64](https://github.com/hashgraph-online/ark-30-blood/actions/runs/52375743975/job/162003175185) | 3,600.000821 s | 125,884 | 13,091,936 | 12,960 KiB | 106.8 ms |
| [Linux ARM64](https://github.com/hashgraph-online/ark-30-blood/actions/runs/52375743975/job/162003174988) | 3,600.018178 s | 98,470 | 10,240,880 | 5,300 KiB | 169.8 ms |
| [Linux x86-64](https://github.com/hashgraph-online/ark-30-blood/actions/runs/52375743975/job/162003174424) | 3,600.007878 s | 88,699 | 9,224,696 | 5,896 KiB | 175.6 ms |
| **Total** | | **313,053** | **32,557,512** | | |

## What passed

Each complete [cycle](../SOAK.md#what-a-completed-cycle-means) contains 104 public calls. The totals below come from the cycle counts and exclude setup and preflight.

- **6,887,166 expected successes.** The verifier reproduced candidate checkpoints for all six profiles. The hybrid proof after a Root-authorized policy upgrade matched the recorded reference-host proof and checkpoint byte for byte. The Blood result remained uncommitted and historical receipts reported unknown delivery.
- **25,670,346 expected errors.** These comprised 24,418,134 rejections, 626,106 consent refusals and 626,106 signer failures. The rejection cases include 3,443,583 individually modified signatures, of which 2,504,424 were post-quantum components. Other checks covered replay against advanced state, expiration, altered terms, inconsistent trust inputs, profile downgrade and missing or altered upgrade history.
- All three negative controls detected a valid proof deliberately placed among expected rejections before the timed run. All six traces had 359 progress records. The largest increase from a worker's initial RSS sample to its sampled peak was 576 KiB. No worker crossed the [time or memory limits](../SOAK.md#time-and-resource-checks).

## Recheck the evidence

Use a full clone at the report revision. Run the following from the repository root.

```sh
python3 -B soak/check.py soak/evidence/52375743975 --run 52375743975 --commit 5293aa69edb867dbc9e67091e92bf83538c5cb71
```

The [saved evidence](evidence/52375743975/) contains the inputs, results and two JSONL traces for each platform. The six trace hashes, executable hashes, registry and lock checksums, package revision and cycle counts also matched the corresponding Actions job logs. The [native installation and diagnostics workflow](https://github.com/hashgraph-online/ark-30-blood/actions/runs/52375724497) reproduced the [candidate build](https://github.com/hashgraph-online/ark-30-blood/actions/runs/52374636800) ZIP and library hashes. All eight consumer tests passed under each of four diagnostic modes per platform. The prebuilt Rust objects were unchanged by consumer instrumentation.

The earlier [snapshot run](https://github.com/hashgraph-online/ark-30-blood/actions/runs/52365011403) passed a different 93-call cycle before the crates.io switch. Its 416,160 cycles are excluded from this report.

## Scope

The test repeatedly verifies synthetic data. It uses prerecorded wallet signatures and a recorded transition from a disposable authority. It exercises the Blood API and native verifier without dispatching effects. A live signer, human consent, trusted clocks, atomic state updates, recovery and delivery still need application-specific validation. These results cannot establish cryptographic strength or substitute for independent security review. This run predates the [agent adapter](../onboarding/README.md), which has its own [native tests](https://github.com/hashgraph-online/ark-30-blood/actions/runs/52392444148).
