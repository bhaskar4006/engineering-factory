# Decision recorded before scoring

Can a search over small rules get a useful CI failure signal earlier than
the Factory's existing three-way chooser? The only action is to reorder
already recorded, hypothetically independent serial checks. Preserve every
occurrence. No CI changes, skipped tests, new dependencies or external models.

## Evidence and separation

- Develop on six Apache Commons histories (codec, compress, imaging, io,
  lang and math), two ABB histories and one LexisNexis UI history.
- Reserve the eleven other histories in ml-citcp/data/origin for confirmation.
  Check schemas, ordering and coverage before scoring. Freeze one challenger,
  its parameters and the comparison code before scoring those projects.
- In each history use the first floor(60% of cycles) to fit priorities.
  Lock them for the remaining cycles. Development scores can guide search.
  A confirmation result cannot start another round on the same data.
- For changing suites, order the known names only within their existing slots.
  Keep repeated observations in relative order within a name. Java cycles
  follow first appearance. Floor runtimes at one millisecond. Count UI
  timeouts as failures. Treat file order as a proxy, never as a verified
  production schedule. Report thin histories and every exclusion.

## Matched search

The reference selects the lowest training total time to first failure among
file order, shortest mean duration and (1 + failures) / mean duration, in
that tie order. Also report those three controls separately.

Use the same 15 initial candidates in every search (the optional 37% checkpoint
rounded up for a budget of 40). Compare stopping there with 25 more distinct
orders proposed by random sampling, one-leader mutation, or recombining a
leader with a per-project specialist and mutating. No looking at future
outcomes to choose an order within a project. Deduplicate by fitted priority
order across development histories. Count every distinct evaluated order,
including failed proposals. Compare 37 matched seeds, 0 through 36.

Select the method with the lowest median development loss across seeds.
Break ties in favor of fewer evaluations, then random, leader, specialists.
Within that method freeze its most frequent winning rule, breaking ties
by lower development loss then a stable rule key. Include the checkpoint
as a fixed control in confirmation. Report search cost and ties. The
repeated seeds measure search variability, not independent projects.

## Score and action

For each failed cycle divide serial time through the first failed check by
total serial time. Average within project, then equally across projects
with at least one failed evaluation cycle. Smaller is better. Report the
same aggregation of nearest-rank p90, paired project differences and a
descriptive 95% paired project bootstrap interval (10,000 resamples).
No claim of independence between related projects.

Only recommend a separate local pilot if at least six confirmation projects
contribute, mean loss improves by at least 5% relative to the reference and
mean p90 worsens by at most two percentage points. Otherwise keep the
incumbent. A tie favors simplicity. Keep the Factory's default and its
project-specific checks in either case. A historical replay cannot establish
live speedups, check independence or release safety.
