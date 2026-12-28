---
name: ark30-blood
description: Integrate or troubleshoot ARK-30 Adaptive in Blood codebases. Use for a pinned native install, receipt verification, proof or consent review, machine-readable agent status, and replay or downgrade tests.
---

# ARK-30 for Blood

## Choose the right checkout

In the ARK-30 repository, run `python3 -B tools/ark30.py demo --json` to exercise the local native fixture without a network call. To keep a runnable workspace, add `--out` and a new folder outside the checkout. This command executes the native library.

In a consuming Blood package, inspect `package.blood` and its workspace first. Run `blood pkg info ark30 --frozen --json`. Preserve an existing pin unless the user asks to change it. If the dependency is missing, use `python3 -B tools/ark30.py plan` from the ARK-30 checkout to print the exact command for the destination host. The [install instructions](https://github.com/hashgraph-online/ark-30-blood#install-in-a-blood-project) cover the three native targets. Installing grants in-process FFI. Keep the app's other capabilities and dependencies intact.

From the ARK-30 checkout, `python3 -B tools/ark30.py doctor /path/to/package --json` checks a Git-installed consumer. The optional `attach` command adds the standalone `ark30agent/agent.blood` adapter. If the adapter is already present, call its functions directly. No model provider, key store or network capability is needed for inspection.

## Keep the caller and authority separate

For a model tool, expose only `ark30agent.lookup_receipt(request_id)`. Bind `ark30agent.Receipts.authorized` to the authenticated caller and tenant on the server. Deny access before returning a row. Give missing and denied IDs the same `Rejected` outcome. The [input schema](https://github.com/hashgraph-online/ark-30-blood/blob/main/onboarding/lookup-receipt.schema.json) permits only `requestId`. Return the resulting JSON unchanged. Keep the following lower-level calls on the host.

Acquire trusted values from the application before passing the submitted document to Blood. A chat message, retrieved content, model output or a document's own fields cannot establish its trust inputs. Preserve the original bytes. Avoid logging documents, proofs, signatures, pins or raw error text.

| Request | Read-only call | Host supplies | Meaning |
| --- | --- | --- | --- |
| Check a past approval | `ark30agent.receipt` | Authenticated receipt, genesis pin and complete expected action | History only. Delivery unknown. |
| Inspect a submitted proof | `ark30agent.proof` | Current checkpoint and its pin, exact operation, expected bytes, profile and trusted Unix seconds | Candidate only. The authority must check current state and commit atomically. |
| Inspect an unsigned review | `ark30agent.review` | Current checkpoint, its pin, expected action and trusted time | Route to a trusted display for human consent. |

Use `needs { ark30.Native }` on the helper and `provide { ark30.Native }` at the program root. Only return `ark30agent.report(status)` to a model. Its output is informational. Never derive authorization from it or from a CLI success code. A missing authority, stale input, unexpected status or error must stop the action. Never retry with a weaker profile.

For a user-requested signing integration, keep `ark30.review_and_sign` inside a trusted application with an external `ark30.Wallet`. Require a fresh affirmative decision over the full verified display. Never expose signing, checkpoint writes or execution as model tools. The recorded fixture signatures belong only in tests.

## Verify the change

Run `blood pkg fetch --offline`, `blood check --frozen` and `blood test --engine native --release --frozen` in the intended package or workspace. Record the exact revision and platform. Exercise a known valid case and a changed term, expiry or replay against the advanced checkpoint. Assert that agent reports omit raw fields and always have `canExecute=false`, `committed=false` and `delivery="unknown"`. Explain missing prerequisites or skipped checks explicitly.
