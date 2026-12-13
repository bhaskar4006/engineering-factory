# Use the factory on your next change

You can keep your language, test runner and repository. The factory is a separate trusted checkout. A small fix needs a convincing example and the existing release process. Bring in another tool when it answers a real question.

## A developer's first change

Say a customer asks for blank names to show “Guest.” Before coding, write the input and expected output for one failure and one thing that must keep working.

| Input | Intended result | What this catches |
|---|---|---|
| Three spaces | “Guest” | Checking only empty strings |
| A name with leading and trailing spaces | The original spaces and name | Calling trim on every name |

If the second row is debatable, ask the product owner whether names are display text or normalized identity. The answer changes the implementation. Save it with the project test. If a shared package changes, [identify direct callers](catalog.md) and agree on the [compatibility example](spec.md) before parallel edits.

1. Reproduce the failure in the project. Check that the other case already passes. A failure caused by setup cannot prove a product bug.
2. Make the smallest correction. Run both examples, relevant project tests and the usual checks. Inspect the complete diff. [The Python lab](onboarding.md) shows the pattern in a disposable checkout. Already produce JUnit XML? [Compare your reports](junit.md) or try [one Go service with a TypeScript client](../examples/welcome/README.md).
3. When a teammate needs context, use the optional [commit comparison](change.md). For instance, from a trusted **Git clone** of this factory with two commits, run the following to see how a review opens.

```sh
python3 -B change.py --repo . --base "$(git --no-replace-objects rev-parse --verify 'HEAD^1')"
```

It reads committed Git metadata. In a Go, Java, TypeScript or other project, supply that checkout and the branch's reviewed base. For shared behavior, a [human handoff](spec.md#a-human-handoff-in-any-language) can describe an API route or any language’s symbol. Run language-specific checks in the project. Only the constrained Python pilot has a built-in candidate writer and Docker verification policy.

4. Give the reviewer the before-and-after example, the invariant, the test results, the remaining uncertainty and the rollback owner. Follow your repository's review requirements. The [optional routing exercise](review.md) never approves or merges a change.
5. After merge, [follow the release revision](pipeline.md) into the named environment. Check the customer journey and the service signal that would make you stop. A green build alone cannot answer either question. Run `python3 canary.py demo` to see a [successful deployment with a slow customer journey](canary.md).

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
