# Measure progress toward autonomy

Run `python3 readiness.py examples/trials.csv`. Four synthetic pairs save 73 active minutes at $23 in incremental cost. One needed rescue, sample size is small, and the verdict is HOLD. The aggregate effort ratio is about 1.18, even though a typical paired comparison shows a 25% reduction. Pair sizes and a costly outlier explain the difference.

## Define the trial before starting

Choose one reversible workflow, service, model and harness revision. Choose a mature observation window, material time saving, review load limit, risk ceiling, cost cap, independent verifier and stop conditions. Match comparable work by scope, difficulty and repository familiarity. Randomize the factory assignment within each pair if appropriate and agreed. Include failures and abandoned attempts. Avoid attributing effects across service, incident or staffing changes.

Copy the [CSV schema](../examples/trials.csv) into private storage. Use an opaque pair ID. The baseline and assisted columns are **total staff minutes**, including design, implementation, review, recovery, manual fallback, maintenance allocation and experiment overhead. Review columns are a subset. Enter incremental nonlabor USD per assisted change. Count all assigned tasks even when someone had to take over.

- `accepted` means successful with only planned human checkpoints. `rescued` indicates additional manual work. `abandoned` means the original approach was dropped. When an issue never reaches a comparable result do not claim savings.
- Set `unsafe` to 1 for an unsafe attempt even if caught. Set `escape` to 1 for a defect found after the prescribed gates. Set `mature` to 1 only after the complete observation window. All flags are required.
- Keep revisions separate. Use a stable definition of comparable work. Report medians, the total effort ratio, rescues, failures and dollars together. The ratio is total baseline minutes divided by total assisted minutes. A claim of tenfold leverage requires equivalent validated outcomes and substantially more evidence than a single benchmark.

```sh
python3 readiness.py reports/trials.csv --minimum 20 --gain-target 0.20 --risk-limit 0.05
```

## Decision rules

**STOP** for any safety event or escape, review minutes growing by more than 10%, or no total time saving. **HOLD** for immature outcomes, rescues, abandonment, too few matched observations, a gain below target or insufficient safety evidence. **DISCUSS** means the team may consider one additional supervised step. The command never changes permissions. Review cost against the approved budget separately and stop for any material service regression.

For zero events in n independent representative observations, a one-sided 95% upper bound is `1 − 0.05^(1/n)`. At a demonstration ceiling of 5%, at least 59 clean observations are required. At 1% the figure is 299. The ceiling is a configurable screening assumption. It is not a recommendation to tolerate production incidents. Correlated examples, repeated peeking and missing failures make the bound unreliable. The program reports no bound for incomplete or nonzero-event records.

## Where autonomy stops

Start with read-only measurement and local test execution. Move one reviewed work class to a supervised build. Add independent jobs only after testing conflicts, a reviewer veto, an unavailable runner, budget exhaustion, stale evidence and recovery. Future unattended staging would require service-specific CI, isolation, authenticated approvals, signed provenance, a stop mechanism and recovery drills. Keep high-consequence changes and production authority with qualified humans. Reassess whenever the model, checks, permissions or task population change.
