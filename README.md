# Engineering Factory

**A simple workflow for building software with AI.**

Start with a result a customer could recognize. A shopper applies a $5 coupon to a $30 order. The connection drops. They tap again. The receipt should still say **$25**.

**Define the outcome → Research and build → Observe**

[Read the illustrated tutorial](docs/ideas.md) · [Use the pattern without installing anything](docs/pattern.md) · [Download the PDF](docs/engineering-factory.pdf)

## Try the pattern

1. **Agree on the goal.** Write one success example and what must keep working.
2. **Investigate in parallel.** Have one agent trace the code and another find a failure case.
3. **Build and verify.** One writer tests a small change locally. [Check a critical rule](docs/contracts.md) when a mistake could be costly.
4. **Review and observe.** [Route review by risk](docs/review.md), [follow the release](docs/pipeline.md) and [check the customer result](docs/canary.md).

## Start a project

This toolkit is one implementation. Use any application stack. [Get the toolkit](docs/sessions.md) and replace `../shop` with a trusted Git checkout. Choose `codex`, `claude` or `kiro`.

```sh
python3 -IB session.py ../shop --client codex --open
```

Omit `--open` to preview. Otherwise the launcher creates a Git worktree and opens one client. In Codex chat send the following. In Claude Code or regular Kiro, use `/factory-goal`.

```text
$factory-goal Fix checkout so retrying a coupon leaves the total unchanged. Keep other coupons working. Add and run local tests.
```

The coordinator delegates where supported and reports any fallback. Only an implementation request allows edits. People decide what ships.

## Try it in two minutes

Open the [checkout demo](examples/contracts/index.html) or [goal composer](examples/sessions/index.html) locally. On GitHub choose **Download raw file** first. For the offline tour run `python3 start.py`.

[Explore ideas](docs/ai-research.md) · [Set an experiment budget](docs/iterations.md) · [Parallel projects](docs/parallel-work.md) · [All tools](docs/tools.md) · [Validation](docs/validation.md) · [Credits](docs/appendix.md) · [MIT](LICENSE)
