# Find a Factory tool

[Start here](../docs/README.md) · [First lesson](../docs/tutorial.md) · [Tests](../tests/README.md)

Start with the [coordinator](../INSTALL.md) and the outcome you want. Use these commands from the repository root when you need more evidence. For example, a [delivery report](../docs/pipeline.md) tells you which revision arrived. A [service check](../docs/canary.md) tells you how one measured interval went.

## Try one offline

```sh
python3 tools/pipeline.py --demo --out reports/tour
```

Open `reports/tour/index.html` to follow sample changes through checks, review and deployment. Use a new output path for each run.

**Updating a saved command?** For a script in this folder, add `tools/` before its name. For example, `python3 pipeline.py --demo --out reports/tour` becomes the command above. Arguments and output paths stay the same. In Python, use `from tools import pipeline`.

## Choose by task

| What you want to do | Source | Guide |
|---|---|---|
| Find packages and dependencies | [discover.py](discover.py) | [Scan local projects](../docs/discovery.md) |
| Check a reviewed system map | [catalog.py](catalog.py) · [architecture.py](architecture.py) | [Explore the map](../docs/architecture.md) |
| Define a change across teams | [spec.py](spec.py) · [change.py](change.py) | [Requirements](../docs/spec.md) · [Compare commits](../docs/change.md) |
| Separate concurrent projects | [worktrees.py](worktrees.py) · [herdr.py](herdr.py) | [Worktrees](../docs/worktrees.md) · [Herdr](../docs/herdr.md) |
| Choose a research budget and compare ideas | [iterate.py](iterate.py) · [research.py](research.py) | [Experiments](../docs/iterations.md) · [Early stopping](../docs/iterations.md#try-adaptive-stopping-with-recall) |
| Try a faster order for local checks | [lab.py](lab.py) | [Test scheduling](../docs/lab.md) |
| Check one finalist on fresh cases | [confirm.py](confirm.py) | [Preview the rule and compare paired results](../docs/confirmation.md) |
| Prepare and test a candidate | [agent.py](agent.py) · [parallel.py](parallel.py) | [Implementation loop](../docs/agent.md) · [Parallel work](../docs/parallel.md) |
| Compare test results and route reviews | [junit.py](junit.py) · [review.py](review.py) | [Named tests](../docs/junit.md) · [Review policy](../docs/review.md) |
| Plan a release and follow each push | [release.py](release.py) · [pipeline.py](pipeline.py) | [Release planning](../docs/release.md) · [Delivery tracker](../docs/pipeline.md) |
| Check behavior after deployment | [canary.py](canary.py) | [Service checks](../docs/canary.md) |
| Understand waiting time and model spend | [dashboard.py](dashboard.py) · [cost.py](cost.py) | [Review queue](../docs/dashboard.md) · [Costs](../docs/cost.md) |
| Decide whether to expand a pilot | [readiness.py](readiness.py) · [retro.py](retro.py) | [Readiness](../docs/readiness.md) · [Retrospective](../docs/retrospective.md) |
| Check documentation links before pushing | [check_links.py](check_links.py) | [Docs index](../docs/README.md) |

## Supporting code

The commands share [file scope checks](file_scope.py), [model response validation](model_output.py), [Claude CLI integration](claude_cli.py), [review calendars](review_calendar.py) and [GitHub delivery data](tracker_github.py). The report templates live here too.

[Tour template](templates/start.html) · [System map template](templates/architecture.html) · [Pipeline template](templates/pipeline.html)
