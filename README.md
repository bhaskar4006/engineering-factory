# Engineering Factory

**A simple workflow for building software with AI.**

Give each project one goal in its own session. The coordinator chooses a workflow and returns one result.

**Define the outcome → Research + Build → Observe**

## Start with one goal

[Set up your project](docs/day-one.md) or open the [Checkout practice folder](docs/parallel-work.md). Send the command and your goal together in chat. Try this in Claude Code or regular Kiro. In Codex, start with `$factory-goal`.

```text
/factory-goal Fix checkout so a retry applies a coupon only once. Keep other coupons working. Add and run local tests.
```

The coordinator can investigate, plan, implement or check a saved report. Where supported, two read-only agents trace the code and find failure cases in parallel. Otherwise the coordinator reports the fallback. It edits and tests only on request. People decide what ships.

[Try two projects](docs/parallel-work.md) · [Workflow diagram](docs/images/goals.png)

## Other ways to use the factory

- [Plan releases](docs/release.md) and [find affected services](docs/architecture.md).
- [Research options](docs/ai-research.md) and [test the winner on fresh examples](docs/iterations.md).
- [Catch new failures](docs/junit.md) and [choose review by risk](docs/review.md).
- [Follow a push to deployment](docs/pipeline.md) and [check customer impact](docs/canary.md).
- [Find review delays](docs/dashboard.md) and [track costs](docs/cost.md).

<details>
<summary>See an example without installing anything</summary>

Simulated checkout target — 99% of requests within 350 milliseconds. The previous version takes 260. The update takes 430. Pause and investigate. Try `python3 canary.py demo`.

</details>

## Try it in two minutes

**Prepare a prompt without installing anything.** Open the [goal composer](examples/sessions/index.html) locally. On GitHub, choose **Download raw file** first. The page prepares text only.

For the full offline tour, use Git and Python 3.11+ on Linux or macOS.

```sh
git clone https://github.com/bhaskar4006/engineering-factory.git
cd engineering-factory
python3 start.py
```

[All features](docs/tools.md) · [Without skills](docs/pattern.md) · [Validation](docs/validation.md) · [Credits](docs/appendix.md) · [MIT](LICENSE)
