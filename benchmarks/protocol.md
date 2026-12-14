# Can local checks finish earlier?

Starting two checks together can save time or leave both competing for the same machine. To find out which happens here, time the same work both ways.

Each paired exercise runs the same trusted Docker example serially and with two workers. No provider, external repository, or CI permissions are needed. Use the reviewed local image from the [onboarding exercise](../docs/onboarding.md). Run only on a machine with two free cores and at least 512 MiB of free memory for the containers plus Docker and system overhead.

```sh
mkdir -p reports
python3 benchmarks/checks.py --blocks 1 --out reports/checks.csv
```

The default block starts 32 short-lived containers, at most two at once. Ten blocks give 40 pairs. Each block has four cases in shuffled order. The faster schedule runs first in half the pairs of each case over an even number of blocks. The comparison includes Python startup, Docker startup, verification and receipt writing. It excludes preparation and teardown of the synthetic source copies. Failed runs stay visible as incomplete output. A nonzero exit invalidates the planned comparison.

- **valid** requires four specific exit codes and filtered source and policy identity.
- **with-design** adds visible design cases on both revisions and checks the exact sets that passed.
- **regression** must reject trimming a nonblank name for that specific reason.
- **already-fixed** must reject an original that already satisfies the acceptance check. The candidate must never start.

Before taking measurements, use ten blocks and keep a two-worker option only if every verdict agrees, the pooled median of paired time reductions is at least 15%, both successful scenarios improve at the median and the pooled two-worker p95 time is at most 110% of the single-worker p95. Define a paired reduction as (serial time − parallel time) / serial time. Use the nearest-rank p95. A faster path on one host does not establish an improvement for a busy shared runner. Keep one worker as the default to avoid increasing resource demand silently.
