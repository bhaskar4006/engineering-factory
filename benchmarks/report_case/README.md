# When a correct fix breaks three tests

In a local exercise we saved the path of a passing 3/3 test report. A focused rerun wrote 2/2 to the same destination. Both paths then pointed to the new file. An older version of this repository's JUnit comparison returned **PRESERVED**. Repeating the full run exposed a regression in the omitted case.

We reproduced this with the [TypeScript example](../../examples/welcome/README.md) and made a [small change](https://github.com/bhaskar4006/engineering-factory/commit/f114a5440e9e734c6c0dce013f4e33592f079b9d). The comparator now checks the files it actually opened. Two names for the same file are invalid. Two separate reports may legitimately have the same bytes.

## Start with the developer's question

**Should two identical reports be accepted?** Ask what “identical” means. Did the user run the tests twice, or does the second path refer to the first file? The tool can detect a reused file. Only the runner and its records can establish that both tests ran on the intended revisions.

From the factory root, run the two new cases. This works with a ZIP and needs no Docker.

```sh
python3 -B -m unittest -v \
  tests.test_junit.Reports.test_reused_destination_cannot_prove_preservation \
  tests.test_junit.Reports.test_independent_files_can_contain_identical_passes
```

## Reproduce the review in a full Git clone

Use a trusted copy with both revisions present. The [preparation script](prepare.py) reads local Git objects into a **new directory**. It executes no historical code. The `src/` layout is a temporary copy for this exercise. Inspect the complete commit and the fixture changes before running the checker.

```sh
python3 -B tools/change.py --repo . --details \
  --base b6798d6320baedfbbec2ef5598c3b8f58b847d58 \
  --head f114a5440e9e734c6c0dce013f4e33592f079b9d
trial=reports/report-case-01
python3 -B benchmarks/report_case/prepare.py "$trial"
git diff --no-index "$trial/original/src/test_junit.py" "$trial/separate/src/test_junit.py"
```

The diff command exits 1 when it finds differences. Review the exported policy and [separate acceptance check](guard.py). Use the pinned image from [the local lab](../../docs/onboarding.md#3-bring-your-own-patch). All remaining commands use the same shell variable.

**First run.** Keep the entire original fixture. Apply only the production code change. Expect a stop with three failing regression tests.

```sh
python3 factory.py --policy "$trial/policy.json" check \
  "$trial/original" "$trial/proposal" --out "$trial/first"
```

Three tests used the same path twice for convenience. They tested diagnostic output, privacy and display limits. None needed two names for the same physical file. Their setup contradicted the new requirement. Before changing a fixture, check with its owner that this behavior is incidental. If a real caller relies on the old behavior, resolve the compatibility question first.

**Second run.** Use the revised fixture on both sides. The policy still names all 20 original regression cases. A separate acceptance test checks the new behavior. The baseline implementation and candidate implementation are unchanged between runs.

```sh
python3 factory.py --policy "$trial/policy.json" check \
  "$trial/separate" "$trial/proposal" --out "$trial/second"
cat "$trial/second/evidence.json"
```

Expect exit codes **0, 1, 0, 0** inside the evidence. The original implementation passes regression and fails acceptance for the intended reason. The candidate passes both. Run all 22 cases with `python3 -B -m unittest -v tests.test_junit` on the repaired checkout. Review the complete project separately. This exercise tests a selected module and cannot publish anything.

## What the alternatives taught us

We ran each row with one and two Docker workers. Both modes gave the same decision in all seven comparisons. The four intentionally incorrect alternatives below were local experiments. The commands above replay the first two rows.

| Implementation and fixture | First blocker |
|---|---|
| Actual repair, original fixture | Three regression tests |
| Actual repair, separate files | Passed |
| Reject equal bytes, separate files | Three regression tests |
| Compare resolved path strings, separate files | Acceptance caught a hard link |
| Check only whether test names differ, separate files | Regression tests |
| Leave the original logic intact, separate files | Acceptance caught the overwritten report |
| Check the two paths with `samefile`, separate files | Passed |

Both valid approaches passed this small exercise. The shipped change compares metadata from the opened files, so a separate path lookup is unnecessary. Run on a stable copy after the test runner finishes. This comparison cannot guarantee that a report was complete or unchanged during the read.
