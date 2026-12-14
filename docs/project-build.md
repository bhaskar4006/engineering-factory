# Get a proposal for your codebase

Once you know what should improve, the next step depends on what is still uncertain. If several designs could work, [let AI explore them](ai-research.md). When the change is clear, `factory-build` can propose an edit and a test in the language and style of the files you select. You see both in chat and decide what to apply.

## Try it in the Factory project

Inspect the [Go handler](../examples/welcome/handler.go). The candidate recognizes `es`. A user who types ` ES ` still gets English. Ask for one change to that candidate. Choose the command for your assistant.

Claude Code or Kiro in a normal chat

```text
/factory-build files examples/welcome/handler.go -- In the candidate only, accept spaces and mixed case for Spanish es. Keep English for other language codes.
```

Codex

```text
$factory-build files examples/welcome/handler.go -- In the candidate only, accept spaces and mixed case for Spanish es. Keep English for other language codes.
```

Look for the exact symbol, a small Go diff and a test. Would a prefix check also translate `es-MX`? That would change the agreed behavior. A useful answer tests both `" ES "` and `"es-MX"`, and leaves the original examples intact. A proposal is unverified until someone runs the tests.

## Use it in an existing project

From your Factory folder, replace `../orders` with an existing project directory and `codex` with `claude`, `kiro` or `all` as needed. Preview the files first.

```sh
python3 -IB skills.py ../orders --client codex --with-build
```

If the preview matches your project, pause other writers during installation and run

```sh
python3 -IB skills.py ../orders --client codex --with-build --install
```

Reopen the application in a fresh session. In Kiro use the regular agent for this command. The optional `factory-guide` handles planning only. Conflicts stop setup. [Compare an older installation safely](portable.md#upgrade-without-losing-local-changes) before changing existing files. In the Factory checkout, [Claude’s shared worker](claude-code.md) can request Write for the Python exercise. Decline writes for `files`.

Replace the Go path and goal with yours. Use one to three approved UTF-8 files up to 24 KiB each. Check paths and contents. Exclude secrets, customer data, links and cases reserved for independent review. The assistant should ask for missing context. Its instructions cannot enforce file isolation. Use your organization's normal access controls.

| Project | Files to consider | Example goal and check |
|---|---|---|
| Java and AWS | Handler, event mapping, public test | Retry failed records only. Test a duplicate and a missing queue setting. |
| TypeScript | Reducer and public test | Count a repeated ID once. Keep IDs with different capitalization distinct. |
| Another stack | One implementation, its caller and a test | Preserve the caller’s behavior. Ask for a test in the existing framework. |

## Verify before sharing

1. Reproduce the failure on the original code. Save one example that already works.
2. Inspect the suggestion. Apply the useful part in your normal editor. Use the project's own test commands. [Compare individual tests](junit.md) if your runner exports JUnit XML.
3. If a case fails, use that result to narrow the next attempt. Stop when the behavior is correct or the limit you agreed on is reached.
4. Follow your team's [review policy](review.md). [Track the release](pipeline.md) and test the same customer behavior in the intended environment.

The project skill leaves all files untouched by design. Developers run the commands separately. For one deterministic Python function, a [separate supervised runner](agent.md) can try up to three patches. Its restrictions apply only to that runner.

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)
