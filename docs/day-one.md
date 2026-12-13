# Use the factory on your next change

You can keep your language, test runner and repository. The factory is a separate trusted checkout. A small fix needs a convincing example and the existing release process. Bring in another tool when it answers a real question.

## A developer's first change

Say a customer asks for blank names to show “Guest.” Before coding, write the input and expected output for one failure and one thing that must keep working.

| Input | Intended result | What this catches |
|---|---|---|
| Three spaces | “Guest” | Checking only empty strings |
| A name with leading and trailing spaces | The original spaces and name | Calling trim on every name |

If the second row is debatable, ask the product owner whether names are display text or normalized identity. The answer changes the implementation. Save it with the project test. If a shared package changes, [identify direct callers](catalog.md) and agree on the [compatibility example](spec.md) before parallel edits.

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

## Work in parallel only where it helps

| Lane | Work | Stop or hand off |
|---|---|---|
| Author | One branch and [worktree](worktrees.md) for the smallest reversible slice | Return the diff, test evidence and remaining risks |
| Researcher | A separate read-only question, such as how callers treat whitespace | Return one counterexample or a bounded measurement. Stop when the decision is clear |
| Peer | Independently check the interface or a failure path using the reviewed revision | Ask for a specific failing case or confirm evidence under project rules |
| Release owner | Keep [one tab per observed push](pipeline.md) | Confirm the actual merge revision, target and customer outcome or escalate missing evidence |

Use ordinary terminal tabs or [Herdr](herdr.md). Never give two writers the same checkout. A shared migration, lockfile or interface is a reason to sequence the work. Keep the worktree and resource budget small until you know the bottleneck.

## Use a skill when you want a second context

In the trusted factory checkout, invoke **one** command directly. For example, run `$factory-grill` in [Codex](codex.md) or `/factory-grill` in [Claude Code](claude-code.md) and describe the disputed examples. Give it reviewed, minimal context. The other six skills are independent choices, including a fresh peer critique on request. Nothing runs on save or commit. If another tool adds friction, drop it and keep the test.
