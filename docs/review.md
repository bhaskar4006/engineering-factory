# Who should review this change?

An author can produce several versions of a fix before a colleague has time to read one. If the disagreement is about the intended behavior, resolve it at the [design stage](pattern.md#1-get-the-decision-right). Then send the reviewer the evidence and the decision that still needs judgment.

In this optional screen, a person supplies the assessment and decides what happens next. Run it once from the trusted checkout. It starts no hook, background process, model call or remote lookup. It cannot approve, publish, merge, edit repository rules or review the Factory itself.

```sh
python3 tools/review.py demo
```

The simulation compares three greeter patches. A bounded fallback qualifies for a human decision, adding a dependency requires an independent peer, and trimming a valid name breaks the contract. The demo writes nothing and cannot support a real decision.

| Result from `check` | Action |
|---|---|
| `AUTHOR_ELIGIBLE` · exit 0 | The human author may decide under the team's existing policy. Inspect the full diff and record that decision through the normal process. All required reviews, CI and release rules still apply. |
| `PEER_REVIEW` · exit 1 | Send the change and the displayed questions to a qualified independent engineer. Unknowns stay open until a person resolves them. |
| `BLOCK` · exit 2 | Repair the regression or evidence problem and verify again. An invalid command also exits 2. |

If a peer is already required, go directly to that person. Skip this tool for routine work where it adds no value. Never use its exit status to authorize another action.

## Decide where a peer helps

Start with [the same goal and test](pattern.md). Compare the actual names of passing cases, including behavior that already worked. Check the size of the change and the people it can affect. A wording correction and a change in money movement can both fit on one line.

A team can use [ordinal risk ratings](math.md#who-should-review-the-change) to prioritize a queue. The screen uses explicit rules. A failed required check stops the change. Money, permissions, shared state, uncertain impact or a costly rollback deserve independent review. A tightly scoped, reversible change with complete evidence may be eligible for the human author under team policy. Preserve all required approvals.

## Rehearse on the greeter

Use Python 3.11+ and the [pinned Docker image](onboarding.md#3-bring-your-own-patch) already present locally. The following exercise uses synthetic inputs. Keep the candidate separate from the evidence.

```sh
trial=$(mktemp -d)
mkdir -p "$trial/candidate/examples/greeter/src"
cat > "$trial/candidate/examples/greeter/src/greeter.py" <<'PY'
def greet(name: str) -> str:
    if not name.strip():
        name = "Guest"
    return f"Hello, {name}!"
PY
python3 factory.py check . "$trial/candidate" --design examples/design.json \
  --out "$trial/evidence"
```

Save the printed Run SHA-256 directly from the trusted runner. The baseline passes the named and padded cases, numbered 0 and 3. The candidate must pass all four. Separate regression and withheld acceptance checks run against both versions.

In a real project, an independent maintainer reviews the design, call sites, data, input bounds, tests, policy and rollback first. They control the scope file outside the author's writable worktree. Only they should opt in with `--pure-local`, and only where existing team rules allow a human author decision. Omitting the flag defaults to a peer. For the rehearsal, play that role with the sample configuration.

```sh
python3 tools/review.py policy --pilot pilot.json --design examples/design.json \
  --pure-local --out "$trial/scope.local.json"
python3 tools/review.py template "$trial/evidence" --policy "$trial/scope.local.json" \
  --design examples/design.json --baseline . --candidate "$trial/candidate" \
  --out "$trial/assessment.local.json"
```

The maintainer supplies Scope SHA-256 separately. Keep both fingerprints from their original trusted sources. Copying values from an assessment or untrusted folder defeats the provenance check. These are factory JSON digests. A digest detects changed content but cannot authenticate the person, machine or original run.

Open `$trial/assessment.local.json` in a local editor. Change only `answers`. For this exact rehearsal, compare your reasoning with the [sample answers](../examples/review/answers.json). Use your own evidence for any other change.

| Field | What a person supplies |
|---|---|
| `contract` | Which design case changed, which must stay the same and what the local tests proved. Include an edge case. |
| `alternative` | The simpler option and the failure, maintenance cost or tradeoff that ruled it out. |
| `complexity` | Define the input and explain worst-case time and additional space. For example, “O(n) time to scan n characters. O(n) space for a copy and the output.” |
| `behavior` | `verified`, `regressed` or `unknown`. Report a regression even if every recorded test passed. |
| `risk` | What happens if the output is wrong? Choose `display-only`, `decision`, `service`, `sensitive` or `unknown`. Check every known caller. |
| `ci` and `ci_evidence` | Before a PR use `pre-pr` and an empty string. Otherwise choose `passed`, `failed` or `unknown`. For `passed`, record the 40-character lowercase commit SHA followed by a space and `run 1234`, `build 1234` or `job 1234` with the actual ID. Check that revision and its results yourself. |

A pure function can choose the wrong recipient, currency or access level. Use `display-only` only for reversible presentation text with verified callers, no sensitive data and no material consequence if incorrect. A graphic that influences an operator's decision still counts as `decision`. A shared or latency-sensitive caller counts as `service`. If the effect or caller is unclear, use `unknown`. Earlier `pure-local` answers remain readable and now require a person to examine actual use. The maintainer's separate `--pure-local` flag still covers scope.

Use one specific sentence per text field. A placeholder, duplicate rationale, missing bound or unsupported claim needs a peer. The screen recognizes only two explicit bounds, each `O(1)` or `O(n)`, for time and space. It cannot establish that a written argument is true.

```sh
python3 tools/review.py check "$trial/evidence" --policy "$trial/scope.local.json" \
  --design examples/design.json --baseline . --candidate "$trial/candidate" \
  --assessment "$trial/assessment.local.json" \
  --trust-policy 'SCOPE_SHA256' --trust-run 'RUN_SHA256'
```

Replace the two quoted values with the trusted fingerprints. Omit either flag to see a peer referral. An incorrect fingerprint blocks the change. Append `--json` for metrics, questions and hashes. The check prints locally and does not reproduce source or assessment text. Protect the metadata too.

## Apply to a real run

- For local verification, supply the project root as `--baseline` and a sparse directory containing only the configured editable paths as `--candidate`. The runner uses the selected baseline tests. Check the rest of the worktree and the complete proposed commit separately.
- For an existing [live design run](agent.md), use its evidence directory and the exact baseline source root. Omit `--candidate` from both commands. Use the runner's printed draft evidence digest for `--trust-run`. The screen checks both review records, the design, the trial ledger and the selected proposal. A [cross-package specification](spec.md) always needs an independent peer.
- A local run without `--design` or a live build without design case results goes to a peer. A simulated or host-only run cannot support the check. Repeat verification after any change to the candidate, baseline, tests, design or policy.
- Use a private directory controlled by the appropriate person. Policy and template creation refuse to overwrite a file and request owner-only file permissions. Protect their parent directories. Keep real assessments and evidence out of Git and shared chat.

## Why a small change can qualify

The maintainer must confirm a reversible, approved design with distinct owners and an isolated function operating on bounded, ordinary scalar values. The screen examines both complete modules. The default ceilings are one editable Python file, 20 added plus removed lines, 60 lines per module, 160 characters per line, branch complexity 4, nesting 2 and evidence age 24 hours. The policy can lower the change, complexity, nesting and age limits. Complexity starts at one and counts decisions and short-circuit operators. It measures branching, separate from the written time and space analysis.

The narrow syntax accepts a single typed function, a stable signature, simple scalar expressions, limited string formatting and methods such as `strip` and `isspace`. Every return must have a provable matching type. Unsupported syntax, imports, external effects, concurrency, changed interfaces and sensitive terms trigger peer review. The checker binds selected source, exact diff, design, policy, evidence and assessment. It requires Docker regression and acceptance results with exits 0, 1, 0, 0 in that order. The baseline acceptance failure must be the expected one. The trusted runner checks markers. This screen checks recorded exits and digests.

For the isolated greeter, there is no external call to time out, shared state to order or request latency budget to measure. No service measurement is inferred. A human must confirm those assumptions about usage. If the code sits on a hot path, handles sensitive data or has unknown callers, route it to a peer even when the text looks simple.

## Challenge the routing decision

In the [70-context exercise](../benchmarks/routing.md), nine of twelve ambiguous descriptions qualified for an author decision when a person wrongly called them harmless. Marking them unknown sent all twelve to a peer. No software can infer that human judgment from syntax.

Try giving the greeter a new exception such as treating “Anonymous” as blank. That input is a valid nonblank name. The four design examples still pass. The [independent check](../checks/guest.py) rejects it. The routing screen separately asks about new equality branches without a matching direct argument example. An example cannot prove every path ran.

The screen compares labels after whitespace, case and Unicode normalization. It recognizes some common sensitive terms in English prose, paths and identifiers. A term such as “author” or “clock” alone should not trigger a referral. “Role” still can. Genuine leading Python docstrings are allowed. The code checks a few explicit contradictions, such as reporting that no tests ran or constant time and space for a full string scan. It cannot understand a service or authenticate a person from text.

## Questions for the independent engineer

Use the questions that fit the design. Cite evidence or explain why a dimension does not apply. A missing observation stays unknown.

| Concern | Evidence to request |
|---|---|
| Behavior and design | Map each requirement to an example on both revisions. Show a counterexample to the rejected alternative and inspect changes outside the named module. |
| Time, space and latency | Derive growth against actual bounds. Compare p95 and p99 under the same workload, including saturation, allocations and the service budget. |
| Parallel work | Identify ownership, ordering, contention, fan-out limits and cancellation. Test duplicate work, races and deadlocks. |
| Faults and exceptions | Exercise partial failure, timeout budgets, bounded retries with backoff, idempotency, cleanup and exception propagation. |
| Security and privacy | Trace untrusted input, permissions, dependencies, storage, logs and data retention. Ask the responsible specialist to review sensitive changes. |
| Maintenance and recovery | Check the smallest reversible alternative, named owner, rollout order, staging journey, stop condition and rollback rehearsal. |
| Local and CI evidence | Review the actual regression and acceptance results, coverage gaps and required integration checks on the exact head. Confirm that the diff under review matches the tested change. |

The tool costs no model tokens. Docker verification still consumes local resources. Inspect the [offline tests](../tests/test_review.py) with `python3 -m unittest tests.test_review`.

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)
