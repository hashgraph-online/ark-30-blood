# ARK-30 for Blood

For integrations, start with the [project skill](.agents/skills/ark30-blood/SKILL.md) and [runnable example](onboarding/demo/main.blood). The package name is `ark30`. The optional read-only adapter is `ark30agent`.

- Run `python3 -B tools/ark30.py plan --json` on the destination machine to get the pinned Git command. Native FFI executes with application privileges. Confirm the target and the caller's intent before adding it.
- Use `python3 -B tools/ark30.py demo --json` for the offline checks. It runs a temporary workspace with synthetic documents and the reviewed binary. The top-level `ok` indicates that the demonstration passed.
- Expose only the [request ID](onboarding/lookup-receipt.schema.json) for model-assisted history lookup. Bind the host's record service to the authenticated tenant and caller. The [report](onboarding/status.schema.json) never authorizes execution. Signing stays in the trusted wallet UI. State changes belong to the authority.
- Use `python3 -B -m unittest discover -s tools -v` for the onboarding tests. For native changes, see the [review](REVIEW.md) and [soak procedure](SOAK.md). Keep the three reviewed archives, Cargo locks and consumer pin in sync.

Use public synthetic fixtures in examples and test reports. Keep private credentials, signed production inputs, user documents and live signer data out of commits, transcripts and model context.
