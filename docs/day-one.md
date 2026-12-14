# Give your project one goal

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)

Think of one improvement you have been meaning to try. Give [`factory-goal`](tutorial.md#2-give-the-coordinator-one-goal) the outcome and a behavior to protect. The first decision is how to recognize a good result.

Stay in your current folder for the steps below. To work on two ideas independently, [open a separate folder and session for each](sessions.md).

A session is one chat in the project you want to work on. Describe the result you need and what must keep working. The assistant coordinates the work. You can [try two practice projects](parallel-work.md) first or [use the pattern without skills](pattern.md).

## 1. Add the command once

Start in the Engineering Factory folder. The installer uses Python 3.11+ on Linux or macOS. Your application can use any language.

<details>
<summary>Need a copy first?</summary>

In a terminal, open the folder containing your application and run

```sh
git clone https://github.com/bhaskar4006/engineering-factory.git
cd engineering-factory
```

</details>

Replace `../orders` in both commands with the path to an existing, trusted project. Replace `claude` with `codex` or `kiro` for those clients.

Preview the files. This step changes nothing.

```sh
python3 -IB skills.py ../orders --client claude --goal-only
```

Review the paths. If they look right, install with other writers paused.

```sh
python3 -IB skills.py ../orders --client claude --goal-only --install
```

Expect one file for Claude Code or Kiro and two for Codex. Repeating the same install adds zero. [Check conflicts and permissions](portable.md) before using the command. The installer leaves settings, existing planning skills and hooks alone.

## 2. Send one request in chat

Reopen your application folder. Use a regular project session with your organization's approved model and access. Select the skill and give it the goal in the same message. Change the example to fit your application.

Claude Code or Kiro

```text
/factory-goal Fix checkout. A valid $5 coupon takes a $30 order to $25. Retrying it leaves the total at $25. Keep other coupons working. Add and run local tests.
```

Codex

```text
$factory-goal Fix checkout. A valid $5 coupon takes a $30 order to $25. Retrying it leaves the total at $25. Keep other coupons working. Add and run local tests.
```

The coordinator can read relevant project files. It can ask two read-only subagents to work at the same time. One traces the behavior. The other looks for failure cases. The coordinator checks both results. Only an explicit implementation request allows edits and local tests. Your client's permissions still apply.

For research, ask “Could a retry apply the same coupon twice? Investigate only.” For planning or a saved delivery report, [see the other workflows](tools.md). A missing decision may pause the session. If delegation is unavailable, the coordinator should say so and do the analysis itself.

## 3. Review one result

For the coupon example, the important evidence is the total after the first request, the total after a retry and a different coupon that still works. A retry on the same order should give the same effect. That property is [idempotence](math.md#what-must-stay-true-on-a-retry). If requests can overlap, ask for [a test that controls the order of operations](contracts.md).

For a small change, put the decision and reason next to the test in the issue. For a shared rule, link the approved design. Send the coordinator only the parts it needs. [See a four-line example](pattern.md#1-get-the-decision-right).

Look for what changed, which tests actually ran, any uncertainty and one next decision. Keep the session active while it works. For another project, open another session in its own folder. [Follow review policy](review.md), then [track the release](pipeline.md) separately.

## Optional tools for narrower questions

The goal command works on its own. The [planning skills](portable.md) let you select a single task. These skills require their own install or `--with-goal` instead of `--goal-only`.

| Task | Claude Code or Kiro | Codex |
|---|---|---|
| Clarify a requirement | `/factory-grill` | `$factory-grill` |
| Investigate a question | `/factory-research` | `$factory-research` |
| Sketch a reversible design | `/factory-design` | `$factory-design` |

### Research a specific file

For the standalone `factory-research` command, use one to three small UTF-8 files (24 KiB each at most). Check each entire path for links and confirm your model may receive the contents. Substitute real project-relative filenames. Use `$factory-research` in Codex.

```text
/factory-research files src/Orders.java template.yaml -- What happens if only the Java handler changes?
```

Expect evidence from both files, an alternative, a test that could prove it wrong and a reason to stop. Missing context should remain explicit. [Try a complete example](../examples/java-sqs/README.md) or [check file selection](portable.md).

If you opted into [`factory-build`](project-build.md), use the same `files … --` form with the chosen goal. Review the proposed edit and test in chat. Apply the useful part yourself.

For a [Java service example](../examples/java-sqs/README.md), a useful review note might read as follows.

> B fails once. Retrying only B preserves three orders in four attempts. Disabling partial retries loses B. Please test a second delivery and confirm the deployed setting.

[Claude Code](claude-code.md) · [Codex](codex.md) · [Kiro](kiro.md) · [Setup and privacy](portable.md) · [All tools](tools.md)

<details>
<summary>Optional exercise with a local Python example</summary>

## Practice the local test in five minutes

Use this exercise only for the trusted bundled example. No Docker or model is needed. From the factory root, make a scratch copy. Run the remaining commands inside that copy. The first test run should find one existing case, `test_regular_name`.

```sh
trial=$(mktemp -d) && cp -R examples/greeter "$trial/" && cd "$trial/greeter"
python3 -B -m unittest discover -s tests -v
```

Add the failure and the invariant. The next command should run three tests and fail only `test_blank`.

```sh
cat > tests/test_display.py <<'PYTEST'
import unittest
from src.greeter import greet

class Display(unittest.TestCase):
    def test_blank(self):
        self.assertEqual(greet("   "), "Hello, Guest!")

    def test_padding(self):
        self.assertEqual(greet(" Ada "), "Hello,  Ada !")
PYTEST
python3 -B -m unittest discover -s tests -v
```

Try `name = name.strip() or "Guest"` as the first indented line of `greet` in `src/greeter.py`. Run the tests again. The score stays at two passes. Padding now fails. Replace that line with the conditional below, keeping the original return.

```python
def greet(name: str) -> str:
    if not name.strip():
        name = "Guest"
    return f"Hello, {name}!"
```

Run `python3 -B -m unittest discover -s tests -v` again and check for three named passes. Return to the factory with `cd -`. A successful factory demo describes its own fixture. Only the tests in your project can tell you about your change. Keep untrusted code in your approved execution environment.

</details>

<details>
<summary>Optional Git commands to review an entire branch</summary>

## Follow one real branch

Stay in the factory checkout for these two optional Git commands. Set `PROJECT` to your working checkout. On a fresh branch at the agreed starting commit, record the base before editing. If work has started, get the reviewed branch point instead. Keep its full SHA with your task.

```sh
PROJECT=/path/to/your/project
BASE_SHA=$(git --no-lazy-fetch --no-replace-objects -C "$PROJECT" rev-parse --verify HEAD)
```

1. Reproduce the failure in the project. Check that the other case already passes. Verify the test names and count. A setup failure or an empty suite cannot prove a product bug.
2. Make the smallest correction. Run both examples, relevant project tests and the usual checks. Inspect the complete diff. [The Python lab](onboarding.md) shows the pattern in a disposable checkout. Already produce JUnit XML? [Compare your reports](junit.md) or try [one Go service with a TypeScript client](../examples/welcome/README.md).
3. After testing and committing in the project, open the [commit comparison](change.md) if a reviewer needs the context. Reuse the saved base to include the full branch.

   ```sh
   python3 -B tools/change.py --repo "$PROJECT" --base "$BASE_SHA" --details
   ```

   Check both printed revisions. Only committed changes appear. Comparing just the latest commit can hide an earlier change to the service. A [human handoff](spec.md#a-human-handoff-in-any-language) can describe an API route or any language’s symbol. The automated writer covers a constrained Python change.

4. Give the reviewer the before-and-after example, the invariant, the test results, the remaining uncertainty and the rollback owner. Follow your repository's review requirements. The [optional routing exercise](review.md) never approves or merges a change.
5. After merge, [follow the release revision](pipeline.md) into the named environment. Check the customer journey and the service signal that would make you stop. Run `python3 tools/canary.py demo` to see a [successful deployment with slow requests](canary.md). Use the [two-report exercise](tutorial.md#monitor) to inspect both results.

</details>
