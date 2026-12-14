# What to run on a timer

Start with the moment someone needs to make a decision. A reviewer may need a fresh queue at the beginning of a shift. A release owner may want a [short watch](pipeline.md#watch-one-real-change) during a rollout. The team can study recurring delays in a separate [monthly retrospective](retrospective.md).

No schedule, hook, credential or background worker is installed. Keep your normal CI tests on changed code. Leave retrospectives separate from implementation.

| Need | Smallest useful cadence | Decision |
|---|---|---|
| A queue regularly sits unnoticed | Optionally refresh it twice during staffed weekdays. A UTC example is `17 9,14 * * 1-5`. | The duty reviewer takes the oldest actionable item. Adjust for local hours. Stop if it changes no decision for two weeks. |
| A release is in progress | Manually start a [bounded delivery watch](pipeline.md) for just that release. | Inspect a failed or absent signal with the service owner. Stop at handoff. |
| The test policy or runner changed | Run `python3 verify.py --docker` on the approved isolated checkout before adoption. | Pause if the known-good or known-bad control produces a surprise. |
| A CI optimization trial has ended | Run [the lab](lab.md) once on the complete pre-agreed window. | Decide whether a prospective comparison merits the engineering time. |
| A skill or factory workflow keeps going wrong | A person starts a [monthly retrospective](retrospective.md). A closed ISO week is available for a short trial. | Test at most one suggested adjustment on fresh examples. Reject regressions. Any rule change needs separate human review. |

A manual queue refresh on an approved private runner looks like this.

```sh
umask 077
mkdir -p reports
python3 tools/dashboard.py --repo 'A=example/service-a' --repo 'B=example/service-b' \
  --hide-titles --output reports/live-queue.html
```

Use a read-only identity, a private output location, a fixed working directory, one run at a time, a timeout and an owner for missing or stale snapshots. Title-free data can still be sensitive. Never publish that report in a public repository.

Keep self-review off file edits, prompts, sessions, commits, pushes and builds. Do not schedule agent calls, approval, merges, deployments, ranking or permission changes. The factory's supervised build is a separate explicit operation that includes two independent model critiques. For a local check without any model call, see [the lab](onboarding.md).

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)
