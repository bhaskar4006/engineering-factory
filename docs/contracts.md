# Check a rule that must never break

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)

Two requests reach checkout almost together. Each sees an unused coupon. Each looks safe on its own. Only the order of their reads and writes reveals the second discount.

The promise is that one order can receive this discount at most once. A safety property rules out a forbidden situation. An invariant must hold at the start and after every step. Finite-state model checking follows every allowed action until it finds a counterexample or runs out of new states.

Use it for a consequential retry, competing updates, inventory conservation or an irreversible transition. A copy edit or routine layout change can stay with its usual tests.

Start by testing one retry. Applying the same request twice should leave the order as it was after the first successful application. That is [idempotence](math.md#what-must-stay-true-on-a-retry). Keep that rule independent of the code that is trying to satisfy it.

## See the problem in a minute

Open the [interactive checkout](../examples/contracts/index.html) locally. On GitHub, choose Download raw file first. Compare AABB and ABAB. Select Start over, then step through the two requests. You can also find it on the offline tour under Can a coupon apply twice?

For the model and database versions, run these in the Engineering Factory folder. Both are offline. The database exercise uses temporary files.

```sh
python3 -IB contract.py demo
python3 -IB examples/contracts/replay.py
```

A shopper uses one $5 coupon on a $30 cart. Two requests, A and B, arrive for that coupon. The [split model](../examples/contracts/split.json) admits a four-step failure.

```mermaid
sequenceDiagram
    participant A as Request A
    participant C as Cart
    participant B as Request B
    A->>C: Read coupon, unused
    B->>C: Read coupon, unused
    A->>C: Apply discount, total 25
    B->>C: Apply discount, total 20
```

The [atomic model](../examples/contracts/atomic.json) checks the current state as part of the write. Only one request can claim the discount. The other sees it was used. All nine reachable states satisfy the rule. This conclusion depends on that write being indivisible.

### Replay the counterexample in a database

The [SQLite exercise](../examples/contracts/replay.py) opens two connections to the same temporary database. Each request reads once and makes one update decision. A four-letter sequence gives the order of those steps. For example, ABAB means A reads, B reads, A decides, B decides.

| Order | Separate check and update | Conditional update |
|---|---:|---:|
| AABB or BBAA | $25 | $25 |
| ABAB, ABBA, BAAB or BABA | $20 | $25 |

The conditional statement changes the test row only while `used = 0`. These are all six step orders for the example. Their counts say nothing about production probabilities. Test your actual isolation level, request identity, timeouts, crashes and retry behavior. An at-most-once rule alone would allow zero discounts. Check that a valid coupon works and another coupon remains usable.

## Give the checker an independent target

“Apply at most once” has a loophole. Disabling every coupon satisfies it. A reviewer should also require a valid coupon to succeed.

The [reviewed rules example](../examples/contracts/rules.json) freezes the variable bounds, initial values and safety rules. It also requires eight examples to work. Either request can succeed alone and both must finish in all six orders. A request that reads an already-used coupon can skip its second turn in the model because it makes no further change. The proposed model supplies the actions. Try the example with its published fingerprint.

```sh
python3 -IB contract.py check examples/contracts/atomic.json \
  --against examples/contracts/rules.json \
  --digest 23e742f6840944c890b47754efd486f25018eeddb055c0669ee5886792714413 --json
```

Expect `HOLDS`, nine states and eight examples checked. Changing the proposed limit to two stops the check. A model that refuses every discount fails the first success case. For a comparison, replace `atomic.json` with `split.json`. The checker reports the safety violation before attempting the examples.

### Use this safeguard on a real change

1. Agree on what the rule means first. Include at least one example that must succeed. Review which real operations the model treats as indivisible.
2. A reviewer owns a separate rules file. Use `bounds`, `initial` and `invariants` from the agreed model plus `cases` instead of `actions`. Supply 1 to 32 named cases. Each gives 1 to 128 action names in `steps` and the required final values for one or more variables in `expect`.
3. The reviewer runs `python3 -IB contract.py fingerprint rules.json` and records the SHA-256 in a separate trusted place. A fingerprint identifies exact bytes, including line endings. It cannot certify the author or the intent. Do not ask the candidate to select the expected digest.
4. Run `check` with both `--against` and `--digest` using a trusted copy of the checker. The checker compares the target, explores all reachable states, then replays the required examples by name with a separate evaluator. Keep the JSON result and both file digests with the application tests. Recheck from a clean checkout for consequential decisions.

The JSON output labels a matching target `digest-matched`. A run without these flags is labeled `exploratory` and checks the model's own rules. It leaves the question of who approved the rules open. Even a pinned target leaves the proposed actions to review. Missing behavior in the model can hide a real bug.

### Challenge the model

Remove `A_sees_existing` from a disposable copy of `atomic.json`. With only the safety rule, the result is still `HOLDS`. When B wins the race, A can get stuck without a second discount. With the pinned examples, `ABBA` now fails. Try removing any one of the eight actions. Each omission must block a positive result. This is a mutation test of the model and its examples. It does not establish general progress or termination.

A second calculation checks what the examples add. It builds a table for all 27 combinations of the three variables and follows the enabled actions until no new states appear. It tries 62 single edits to the guarded example. These omit an action, change one condition or assignment, or remove, double or reverse an increment.

| First reason to stop | Edits | Interpretation |
|---|---:|---|
| Safety violation | 4 | A second discount is reachable. |
| Required example fails | 30 | The safety rule alone holds. A customer outcome fails. |
| Inconclusive | 28 | Coverage or domain checks prevent a conclusion. |
| All checks hold | 0 | No edit in this set qualified. |

With Node.js 20+, run `node benchmarks/contract_mutations.mjs` to check the [recorded cases](../benchmarks/contract_mutations.csv). Run `python3 -m unittest tests.test_contract` to compare the Python checker to the same table. This [second calculation](../benchmarks/contract_mutations.mjs) is specific to the coupon example. It shares the requirements and model with the Python checker. Agreement cannot reveal a missing business requirement. An inconclusive result does not establish a defect.

## Check your own model

Save the following as `stock.json`. A warehouse has two items. Selling one must preserve the total number of items accounted for.

```json
{
  "bounds": {"available": 2, "sold": 2},
  "initial": {"available": 2, "sold": 0},
  "actions": [
    {"name": "first", "when": {"available": 2}, "add": {"available": -1, "sold": 1}},
    {"name": "last", "when": {"available": 1}, "add": {"available": -1, "sold": 1}}
  ],
  "invariants": [
    {"name": "ConserveStock", "sum": ["available", "sold"], "min": 2, "max": 2}
  ]
}
```

```sh
python3 -IB contract.py check stock.json --json
```

Expect `HOLDS` and three reachable states. Delete the `"sold": 1` increment from the second action, keeping the JSON valid. Run it again. Expect `VIOLATED` with the steps `first` and `last`. Restore the example, then try `--max-states 2` for an inconclusive search.

In a [prepared session](sessions.md), substitute `.factory-tools/contract.py` for `contract.py`. That copy supports `check` with your own model. The bundled demo data stays in the Factory folder. For an existing toolchain, use your team's established checker.

### Describe the model precisely

- `bounds` assigns each variable an inclusive upper bound between 1 and 1,000,000. Values start at zero or above. `initial` sets every variable. Declare up to 24 variables, 64 actions and 24 rules. Names start with a letter and use up to 48 ASCII letters, digits, hyphens or underscores.
- An action is enabled when all its `when` equalities hold. An empty map always matches. `set` assigns integers. `add` applies nonzero signed changes. Updates happen together, with one operation per variable. Separate the steps a real system could interrupt.
- An invariant adds distinct variables in `sum`, then applies inclusive `min`, `max` or both. One variable is a valid sum. Only declarative JSON is accepted. The checker never runs expressions from the model.
- The search follows all reachable states in breadth-first order and remembers earlier visits. It checks the initial state too. A failure includes the path to a violating state. For a complete search with unit-cost steps, the first counterexample uses the fewest steps. Cycles do not force repeated work.
- The input limit is 64 KiB. The default is 25,000 distinct states, adjustable up to 50,000. The checker also stops at 500,000 enabled transitions. These limits are independent of the research budget. The checker tests each new in-domain state as soon as it reaches it. An observed violation still produces a counterexample when there is no room to queue that state. In the JSON, `states` counts retained states and `examined` counts safety checks. A limited search can check more states than it retains.

| Result of `check` | Exit | Meaning |
|---|---:|---|
| `HOLDS` | 0 | The reachable model was exhausted and every stated safety rule held. |
| `VIOLATED` | 1 | A reachable counterexample was found or a required example failed. Replay it against the implementation. |
| `INCONCLUSIVE` | 2 | A budget, a domain boundary, an unexercised action or a model with no state change prevents a positive claim. |
| Bad input | 2 | Fix the data or the path. No proof was produced. |

`demo` exits successfully when it reproduces both expected outcomes, including the failure. For a required check use `check`, retain the model digest and treat every nonzero exit as unresolved.

## Carry the rule through release

For a critical change, put this short chain of evidence in the ordinary pull request. If a dependency changes, revisit the claims that relied on it.

| Claim | Evidence to keep | What calls for another check |
|---|---|---|
| The team agreed on the right behavior | The requirement, success cases, reviewed digest and assumptions | A different definition of a coupon, retry or cart |
| The model satisfies that rule | The model digest, trusted checker revision and JSON result | A changed model, rule or checker |
| The application implements the model | A regression test at the reviewed commit, including the real database or service boundary | A storage, isolation, timeout or implementation change |
| Customers received the fix | The [deployed revision](pipeline.md), target environment, observation time and [customer check](canary.md) | A new build, another rollout or stale evidence |

For example, if the release replaces the database with a cache and an asynchronous writer, the old proof still describes the old model. Recheck whether the new write is indivisible. Route unresolved high-impact assumptions to [peer review](review.md).

## Where the proof ends

List the assumptions behind each indivisible operation. Check that the actual implementation enforces them. The checker proves safety for the finite model only. It cannot establish eventual completion, availability, timing, optimality or equivalence to application code. A terminal state can be intentional. For distributed protocols, unbounded data or progress guarantees, use a suitable specialist tool and review the model with a peer.

[One goal per project](sessions.md) · [Explore alternatives](iterations.md) · [Review by risk](review.md)

## Further reading

The separation between the proposed solution and a fixed target follows an idea from Meta's [AutoFormBench paper](https://github.com/facebookresearch/autoformbench/blob/main/paper.pdf) and [evaluation guide](https://github.com/facebookresearch/autoformbench/blob/main/harbor/README.md). AutoFormBench supplies expert-reviewed mathematical statements and checks Lean proof submissions independently. A formal statement can still miss the human intention. [Lean Kernel Verify](https://github.com/facebookresearch/lean_kernel_verify) illustrates the importance of distinguishing a negative result from uncertainty. This toolkit uses a small finite-state checker and ordinary application tests. It contains no Lean proofs or benchmark tasks. For larger systems see [TLA+](https://lamport.azurewebsites.net/tla/tla.html).
