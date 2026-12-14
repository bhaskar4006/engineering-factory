# Did the fix break a passing test?

A developer fixes blank names. The test report still says two out of three. The reviewer opens the [original results](../examples/junit/base.xml) and the [new results](../examples/junit/regression.xml) side by side. The blank-name test now passes, but valid names have lost their spacing.

Comparing tests by name reveals both changes. A reviewer can now concentrate on the behavior the greeting should preserve.

```sh
python3 tools/junit.py demo
python3 tools/junit.py compare examples/junit/base.xml examples/junit/regression.xml --details
python3 tools/junit.py compare examples/junit/base.xml examples/junit/missing.xml
python3 tools/junit.py compare examples/junit/base.xml examples/junit/fixed.xml
```

The demo runs three synthetic comparisons and exits 0. The individual examples deliberately return 1, 3 and 0. A [green but incomplete report](../examples/junit/missing.xml) dropped the padding check. The [complete repair](../examples/junit/fixed.xml) kept both earlier passes and fixed the blank input.

## Compare two reports from your existing runner

Run the same checks separately against the trusted baseline and proposed revision. Keep the test selection, runner options, environment and test definitions comparable. Save one fresh JUnit XML report per revision in a private directory. Verify the runner exits, commit IDs and expected test inventory independently. A process crash, stale file or different filter can make a report misleading.

Before rerunning, archive the first report if your runner always writes to the same path. Two paths pointing to one physical file, including hard links, return `INVALID`. A focused 2/2 rerun after a full 3/3 pass can hide a regression in the omitted case. With an archived baseline the missing test gives `INCOMPLETE`. Independent files can legitimately contain identical bytes. The comparator cannot prove which revision created a report.

For a pair exercise using an actual change in this repository, [replay the fix that broke three tests](../benchmarks/report_case/README.md). Decide whether the failures show a customer regression or a fixture that needs a separate file.

```sh
python3 tools/junit.py compare local/base.xml local/candidate.xml
python3 tools/junit.py compare local/base.xml local/candidate.xml --details
```

This optional Python 3.11+ command reads two local files. It runs no tests, follows no schema links, makes no requests and writes no reports. Default output contains counts and fixed diagnostics. Use `--details` in a private terminal to show up to 100 escaped identities per group. Names can contain sensitive parameters. Test output, exception messages, source file attributes and property values stay out of the display.

| Result | What it means | Exit |
|---|---|---|
| `REGRESSION` | At least one previously passing case now fails or errors. Investigate that loss first. | 1 |
| `UNRESOLVED` | A failure remains or a newly added case fails. | 1 |
| `INCOMPLETE` | A test disappeared, either report is empty, or either side contains an error, skip or retry without a higher-priority failure above. | 3 |
| `IMPROVED` | Every old test remains, every candidate case passes and at least one earlier failure is fixed. | 0 |
| `PRESERVED` | All prior cases still pass. Additional passing cases may be present. | 0 |
| `INVALID` | The input is unsafe, unsupported, ambiguous or internally inconsistent. Regenerate the report. | 2 |

No result grants approval. A test with the same name could have been weakened. Inspect the assertions and run your normal integration checks.

## How cases match

The identity is the full path of named `testsuite` elements, the optional `classname` and the exact case name. A direct `testcase` under `testsuites` requires a class. Order, wrapper title, file location and duration do not determine identity. A rename becomes one missing and one new test. Duplicate identities are rejected even if files differ.

The summary separates preserved passes, newly broken cases, newly skipped cases, fixes, additions and disappearances. Unresolved cases include uncertain transitions and nonpassing new tests. A new failure counts under both new and unresolved. Skipped or flaky baselines cannot establish a clean improvement.

## Supported XML

- Use UTF-8 XML 1.0 with a `testsuite` or `testsuites` root, named suites and individual `testcase` elements. A plain case passes. One `failure`, `error` or `skipped` marks another outcome. Recognized Surefire `flakyFailure`, `flakyError`, `rerunFailure` and `rerunError` markers make evidence uncertain. Declared totals must agree with the individual cases, including descendants.
- Node 24.22.3 was exercised on real per-case `node --test --test-reporter=junit` output, including direct cases, nested `describe` suites and skip or TODO markers. See the [Go and TypeScript exercise](../examples/welcome/README.md). Verify that each case appears. Some environments emit one file wrapper. The comparator rejects common file-only wrappers, hidden parent tests that disagree with summary counts, cancellations and conflicting outcomes. Keep the runner's normal isolation for untrusted tests.
- pytest 8.4.2 on CPython 3.12.14 was checked with both xunit1 and xunit2 reports. JUnit Platform Console standalone 1.13.4 on OpenJDK 21.0.13 was checked with `TEST-junit-jupiter.xml`. Each runner exposed the same equal-score regression and complete repair. Maven Surefire coverage uses [synthetic fixtures](../tests/test_junit.py) only.
- JUnit XML varies by reporter. Unsupported tags, case or suite attributes, empty identities and inconsistent counts stop the comparison. Compare matching report pairs separately for each engine or shard. A report cannot reveal a shard missing from both revisions.
- Each report is a regular file of at most 2 MiB, 10,000 cases, 50,000 elements, 16 levels and 40 attributes per element. Identity components are at most 512 printable characters. Links, DTDs, entity declarations and processing instructions are refused. Standard XML escapes are accepted.

## When Node reports just one file

Inspect the raw report privately. If you only see a wrapper such as `client.test.mts`, keep the regular isolated project suite and its results. For a trusted standalone file using Node’s built-in test API, run this supplemental diagnostic from that file’s directory. A fresh temporary folder keeps the previous observation intact.

```sh
report=$(mktemp -d) && node --test-reporter=junit client.test.mts > "$report/client.xml"
```

Record the exit status and confirm that each expected case appears by name. This command executes the file directly and can omit suite setup or other files. Avoid using it on untrusted tests. For the bundled client use [the exercise runner](../examples/welcome/README.md) to supply its inputs and verify the exact three case names and outcomes.

Run `python3 -m unittest tests.test_junit` to check the comparator locally.

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)
