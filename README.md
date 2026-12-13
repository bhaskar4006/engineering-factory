# Engineering Factory

**A simple workflow for building software with AI.**

Describe what should change and what must keep working. Start one session per project. A coordinator chooses how to investigate, plan, implement or assess a release report.

**Define the outcome → Research + Build → Observe**

## Start one project

Use Git and Python 3.11+ on Linux or macOS. Your application can use any language. Replace `../shop` with a trusted checkout. Choose `codex`, `claude` or `kiro`.

```sh
git clone https://github.com/bhaskar4006/engineering-factory.git
cd engineering-factory
python3 -IB session.py ../shop --client codex --open
```

This creates one Git worktree from committed code and opens your client there. Omit `--open` to preview. Send the command and goal together in chat. In Claude Code or regular Kiro, use `/factory-goal` instead.

```text
$factory-goal Fix checkout so a coupon applies once, even after a retry. Keep other coupons working. Add and run local tests.
```

When supported, two read-only agents work in parallel. Only the coordinator edits, and only on request. People decide what ships.

[First setup and parallel projects](docs/sessions.md) · [Practice first](docs/parallel-work.md) · [Use an existing folder](docs/day-one.md) · [Workflow diagram](docs/images/goals.png)

## What else can it do?

- [Let AI propose ideas](docs/ai-research.md) and [test the winner on fresh examples](docs/iterations.md).
- [Check a critical rule](docs/contracts.md) and replay a failure against SQLite.
- [Plan releases](docs/release.md), [map dependencies](docs/architecture.md) and [route review by risk](docs/review.md).
- [Catch test regressions](docs/junit.md) and [check costs](docs/cost.md).
- [Follow a push](docs/pipeline.md), [check impact](docs/canary.md) and [find delays](docs/dashboard.md).

## Try it in two minutes

Draft a prompt with the [goal composer](examples/sessions/index.html). See why a $5 discount can apply twice in the [checkout demo](examples/contracts/index.html). Open either file locally. On GitHub, choose **Download raw file** first. For the offline tour run `python3 start.py`.

[Illustrated guide](docs/ideas.md) · [All tools](docs/tools.md) · [Without skills](docs/pattern.md) · [Validation](docs/validation.md) · [Credits](docs/appendix.md) · [MIT](LICENSE)
