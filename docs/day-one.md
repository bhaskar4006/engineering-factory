# Use the factory in your own project

Prefer your current workflow? [Use the pattern without installing anything](pattern.md).

**Keep your application where it is.** A skill is a short set of instructions for your coding assistant. Start with three skills for questions, research and design. Use just the one you need.

## 1. Add them once

Use Python 3.11+ on Linux or macOS. Start in the Engineering Factory folder.

<details>
<summary>Need a copy first?</summary>

In a terminal, open the folder containing your application and run

```sh
git clone https://github.com/bhaskar4006/engineering-factory.git
cd engineering-factory
```

</details>

In **both** terminal commands replace `../orders` with your existing application folder and `claude` with `codex`, `kiro` or `all` if needed.

Want a proposed patch in your project's language? Add `--with-build` to both commands for an [optional fourth skill](project-build.md).

**Preview** the changes. This command only lists files.

```sh
python3 -IB skills.py ../orders --client claude
```

Check the project path. `ADD` means a new file and `SAME` means the file is already there. If the paths look right, **install** the missing files with other writers paused.

```sh
python3 -IB skills.py ../orders --client claude --install
```

With the default three skills, expect `Added 6 files` on a clean Claude Code or Codex project, 4 for Kiro and 16 for all three. Repeating the command adds zero. A conflict stops setup. [Resolve it without replacing local files](portable.md). Existing settings, project instructions and hooks stay in place.

## 2. Ask one useful question

Open **your application folder** in a fresh session. Type `/` in Claude Code or Kiro, or `$` in Codex. Pick one skill in chat. If you can't find it, [check the installation](portable.md#what-gets-copied).

| If you're asking… | Try this in chat |
|---|---|
| What haven't we decided? | `/factory-grill Should successful orders ever run twice?` |
| What should I measure? | `/factory-research Our Java worker retries the whole batch. How can we detect lost orders?` |
| What do we intend to build? | `/factory-design Retry failed orders only. Keep one write per order. Preserve the API.` |

In Codex, start each skill with `$`. For example, type this in chat.

```text
$factory-research Our Java worker retries the whole batch. How can we detect lost orders?
```

Give the [research skill](ai-research.md) a goal and what must keep working. It can develop an idea independently, try to disprove it and refine it once. Text questions ask for no file reads. If one test settles the question, go straight to the test.

### Research a specific file

Use one to three small UTF-8 files (24 KiB each at most). Check each entire path for links and confirm your model may receive the contents. Substitute real project-relative filenames. Use `$factory-research` in Codex.

```text
/factory-research files src/Orders.java template.yaml -- What happens if only the Java handler changes?
```

Expect evidence from both files, an alternative, a test that could prove it wrong and a reason to stop. Missing context should remain explicit. [Try a complete example](../examples/java-sqs/README.md) or [check file selection](portable.md).

If you opted into [`factory-build`](project-build.md), use the same `files … --` form with the chosen goal. Review the proposed edit and test in chat. Apply the useful part yourself.

## 3. Take the result to review

Use your normal editor and project tests. Put the example, the result and one uncertainty in your pull request. For the [Java exercise](../examples/java-sqs/README.md), that might read as follows.

> B fails once. Retrying only B preserves three orders in four attempts. Disabling partial retries loses B. Please test a second delivery and confirm the deployed setting.

Follow [your review rules](review.md). After the next push [follow the release](pipeline.md) and verify the customer outcome with the owner.

[Claude Code](claude-code.md) · [Codex](codex.md) · [Kiro](kiro.md) · [Setup and privacy](portable.md) · [All tools](tools.md)

<details>
<summary>Optional exercise with a local Python example</summary>

## Practice the local test in five minutes

Use this exercise only for the trusted bundled example. No Docker or model is needed. From the factory root, make a scratch copy. Run the remaining commands inside that copy. The first test run should find **one** existing case, `test_regular_name`.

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

Try `name = name.strip() or "Guest"` as the first indented line of `greet` in `src/greeter.py`. Run the tests again. The score stays at two passes. **Padding now fails.** Replace that line with the conditional below, keeping the original return.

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

Stay in the factory checkout for these two optional Git commands. Set `PROJECT` to your working checkout. On a fresh branch at the agreed starting commit, record the base **before** editing. If work has started, get the reviewed branch point instead. Keep its full SHA with your task.

```sh
PROJECT=/path/to/your/project
BASE_SHA=$(git --no-lazy-fetch --no-replace-objects -C "$PROJECT" rev-parse --verify HEAD)
```

1. Reproduce the failure in the project. Check that the other case already passes. Verify the test names and count. A setup failure or an empty suite cannot prove a product bug.
2. Make the smallest correction. Run both examples, relevant project tests and the usual checks. Inspect the complete diff. [The Python lab](onboarding.md) shows the pattern in a disposable checkout. Already produce JUnit XML? [Compare your reports](junit.md) or try [one Go service with a TypeScript client](../examples/welcome/README.md).
3. After testing and committing in the project, open the [commit comparison](change.md) if a reviewer needs the context. Reuse the saved base to include the full branch.

   ```sh
   python3 -B change.py --repo "$PROJECT" --base "$BASE_SHA" --details
   ```

   Check both printed revisions. Only committed changes appear. Comparing just the latest commit can hide an earlier change to the service. A [human handoff](spec.md#a-human-handoff-in-any-language) can describe an API route or any language’s symbol. The automated writer covers a constrained Python change.

4. Give the reviewer the before-and-after example, the invariant, the test results, the remaining uncertainty and the rollback owner. Follow your repository's review requirements. The [optional routing exercise](review.md) never approves or merges a change.
5. After merge, [follow the release revision](pipeline.md) into the named environment. Check the customer journey and the service signal that would make you stop. A green build alone cannot answer either question. Run `python3 canary.py demo` to see a [successful deployment with a slow customer journey](canary.md).

</details>
