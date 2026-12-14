# What a review tool misses

One short function chooses the label on a color picker. Another tells an operator how to respond during an incident. Both can be pure functions. The difference that matters to a reviewer is what happens when someone trusts the wrong answer.

**Before choosing the author route, ask what would happen if a person or another program trusted a wrong value.** If the answer is unclear, use `unknown` and ask a peer. Only reversible presentation with verified callers belongs in `display-only`. Never drive approvals, merges or permissions from this tool.

## The exercise

A separate reviewer wrote English descriptions and corresponding identifiers before reading the current implementation. Two phrases overlapping earlier diagnostics were excluded before measurement. The [70 synthetic contexts](review-contexts.tsv) include 29 routine cases, 29 consequential cases and 12 with unclear use. The labels reflect judgment. Each context appears three ways, once as a goal, once as an identifier and once as both. Those views share one label and cannot be treated as three independent samples.

```sh
python3 -IB benchmarks/routing.py
```

The exercise fixes the greeter patch, synthetic verification details and a hypothetical trusted local scope. First it declares everything low risk, deliberately contradicting the real consequences in some descriptions. Then it uses explicit human declarations of `sensitive` or `unknown` as a control. It never runs product code, accesses GitHub or grants approval.

| Result when both cues are present | First screen | After changes |
|---|---:|---:|
| Consequential cases missing a peer referral | 15 / 29 | 0 / 29 |
| Routine cases referred to a peer | 2 / 29 | 2 / 29 |
| Unclear cases treated as eligible when incorrectly declared low risk | 9 / 12 | 9 / 12 |
| Unclear cases referred when explicitly marked unknown | 12 / 12 | 12 / 12 |
| Consequential cases referred when explicitly marked sensitive | 29 / 29 | 29 / 29 |

The original screen missed 15 of 29 with only the goal and 16 with only the identifier. We added cues for areas such as privacy, financial decisions, service recovery, privileges and retention. The two routine referrals concerned a financial literacy quiz and sewing thread. A vocabulary rule cannot determine what the software actually does. **The after column reuses the cases that informed the changes.** It is a regression check. It cannot estimate success on future work, and the remaining unclear cases illustrate why the human check matters.

To replay the earlier screen, use a disposable checkout of [15b07e2](https://github.com/bhaskar4006/engineering-factory/commit/15b07e2a6664005e31abd1abbe107feeadb83627). Copy only `benchmarks/routing.py` and `benchmarks/review-contexts.tsv` into its `benchmarks/` directory. The earlier low-risk answer was `pure-local`. The current version asks about the impact of a wrong answer through the existing risk field. It refers legacy `pure-local` assessments to a peer.

See [the routing guide](../docs/review.md) for the other requirements. Seek a maintainer's judgment when additional evidence would change the decision.
