# Connect a Blood app to an AI assistant

An agent can ask whether a particular request has a verified receipt. The app decides whether the caller may see that request, retrieves the trusted record and runs verification locally. Only a small status object crosses back into the conversation.

## Run the example

From the [ARK-30 checkout](../README.md), use Python 3.11+, [Blood 0.0.25](https://github.com/anomalyco/blood/releases/tag/v0.0.25) and native Clang. The example executes the reviewed library for your machine, with no account, model key or network call.

```sh
python3 -B tools/ark30.py demo --out ../ark30-demo
```

This creates a new workspace with a synthetic Root-authorized policy upgrade and a Hybrid Standard approval. It runs the checks and native tests and shows four outcomes. Inspect [the program](demo/main.blood) and [the tests](demo/agent_tests.blood). To experiment, edit the saved copy of `demo/main.blood` and rerun `blood run demo.main --release --frozen` in that workspace. Change the expected approver or revision to see an assertion fail.

Omit `--out` for a disposable workspace. Add `--json` to any subcommand to get one JSON result on stdout. Exit code 0 means the development command succeeded. It carries no application authority.

## Add the helper to an existing app

1. Run `python3 -B tools/ark30.py plan` in this checkout on the target machine. Inspect the printed `blood pkg add` command and its explicit native FFI grant. Run it in the consuming package, then keep the manifest and lockfile in version control. If you have an existing pin, compare it before making changes.
2. Back in this checkout, run the following commands. The example assumes the consuming package is in the adjacent `my-app` folder. For a workspace, select the member containing `package.blood`.

```sh
python3 -B tools/ark30.py doctor ../my-app
python3 -B tools/ark30.py attach ../my-app --skill
```

The doctor checks the Git dependency, full revision, architecture, grants, offline cache and frozen type check. It expects the [reviewed Git installation](../README.md#install-in-a-blood-project). A self-contained demo uses a workspace dependency instead.

`attach` adds [ark30agent/agent.blood](ark30agent/agent.blood) to your package, checks it and confirms Blood can resolve the module. It leaves your entry point, manifest, lockfile and existing agent instructions alone. Omit `--skill` to skip copying the project-local [coding skill](../.agents/skills/ark30-blood/SKILL.md). Repeating the command preserves identical files and stops on conflicts. For a custom source layout, put the adapter under the source root yourself and run `blood check --frozen`.

## Expose one read-only tool

Register `ark30_lookup_receipt` in your tool runner with the [input schema](lookup-receipt.schema.json) and [output schema](status.schema.json). Validate the request against the input schema before invoking Blood. Reject additional fields. This package supplies the Blood handler and schema. Your application supplies authentication, authorized storage access and the tool transport.

**Input**

```json
{"requestId":"req-814"}
```

**Blood handler**

```blood
pub fn check_request(request_id: str) -> str needs { ark30agent.Receipts, ark30.Native } {
    ark30agent.lookup_receipt(request_id)
}
```

Provide `ark30.Native` and an implementation of `ark30agent.Receipts` at the root. [DemoStore](demo/main.blood) is a one-record fixture. In your own `authorized` method, bind the session and tenant on the server, enforce access, and fetch the original evidence, separately authenticated receipt, trusted genesis pin and complete expected terms. Return `.Rejected` for either a missing or an inaccessible request. The adapter checks the returned request ID again. Never let the agent choose the pin, expected action, checkpoint, profile or clock.

**Output for the sample request**

```json
{"status":"historical","canExecute":false,"committed":false,"delivery":"unknown"}
```

Return that JSON object to the agent. The response is intentionally too small to carry free-form instructions, personal fields, a signature or a checkpoint. The response itself has no authority. Prevent execution and signing in your tool permissions as well.

| Status | What the assistant can say or do |
| --- | --- |
| `historical` | “A prior approval was verified. Delivery is unknown.” |
| `proof-candidate` | Explain that the host still needs to verify and atomically accept the proof against current state. |
| `awaiting-consent` | Refer the person to the trusted wallet UI to review all terms. |
| `rejected` | Stop. Keep missing, unauthorized and mismatched records indistinguishable. |
| `too-large` | Stop. Check the original document limits. Never truncate signed bytes. |
| `unavailable` | Stop. Check the native installation or upstream service. |
| `refused` or `signer-failed` | Stop. Require a new user-initiated review before another signing request. |

The receipt lookup returns history or an error. The host can separately call `ark30agent.proof` and `ark30agent.review` with trusted inputs and use `ark30agent.report` to project the result. The adapter never requests signatures. For wallet integration see the [wallet contract](../ark30/wallet.blood).

## Ask a coding agent

After installing the optional skill, try this prompt in the consuming project.

> Use $ark30-blood to inspect our installation. Connect receipt lookup to our existing authenticated request store. Only let the model submit a request ID. Test a valid approval, another tenant’s ID and an altered revision. Show the frozen test results and leave signing and execution out of the tool.

Other coding assistants can read [AGENTS.md](../AGENTS.md). If there is no authenticated store yet, run the synthetic example and identify the missing integration point.
