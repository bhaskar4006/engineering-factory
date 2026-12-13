# Check a rule that must never break

A **safety property** says which situations are forbidden. An **invariant** is a rule that must hold initially and after every allowed step. **Finite-state model checking** starts with the initial situation and follows every enabled action until it finds a violation or runs out of new states.

Use it for a consequential retry, competing updates, inventory conservation or an irreversible transition. A copy edit or routine layout change can stay with its usual tests.

A smaller question comes first. Would repeating the request leave the order unchanged? That is [idempotence](math.md#what-a-retry-must-preserve). A checker can test a precise model of the rule. Keep the rule separate from the code that is trying to meet it.

## See the problem in a minute

Open the [interactive checkout](../examples/contracts/index.html) locally. On GitHub, choose **Download raw file** first. Compare AABB and ABAB. Select **Start over**, then step through the two requests.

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

### Replay the counterexample

In the [SQLite demonstration](https://github.com/bhaskar4006/engineering-factory/blob/b3ecaee32b82229c37cf83df06ef8a547291be8d/examples/contracts/replay.py), two connections share a temporary database. Each request reads once and decides once. ABAB means A reads, B reads, A decides and B decides.

| Order | Separate check and update | Conditional update |
|---|---:|---:|
| AABB or BBAA | $25 | $25 |
| ABAB, ABBA, BAAB or BABA | $20 | $25 |

The conditional statement changes the test row only while `used = 0`. These are all six step orders for the example. Their counts say nothing about production probabilities. Test your actual isolation level, request identity, timeouts, crashes and retry behavior. An at-most-once rule alone would allow zero discounts. Check that a valid coupon works and another coupon remains usable.

## Give the checker an independent target

“Apply **at most once**” has a loophole. Disabling every coupon satisfies it. A reviewer should also require a valid coupon to succeed.

The [reviewed rules example](../examples/contracts/rules.json) freezes the variable bounds, initial values and safety rules. It also requires eight examples to work. Either request can succeed alone and both must finish in all six orders. A request that reads an already-used coupon can skip its second turn in the model because it makes no further change. The proposed model supplies the actions.

### Challenge the model

Suppose an edit prevents one of the requests from finishing when the other wins. There is still no double discount. A success example catches the missing outcome. Deliberately changing a single condition or action to check whether the tests notice is **mutation testing**.

A second calculation checks what the examples add. It builds a table for all 27 combinations of the three variables and follows the enabled actions until no new states appear. It tries **62 single edits** to the guarded example. These omit an action, change one condition or assignment, or remove, double or reverse an increment.

| First reason to stop | Edits | Interpretation |
|---|---:|---|
| Safety violation | 4 | A second discount is reachable. |
| Required example fails | 30 | The safety rule alone holds. A customer outcome fails. |
| Inconclusive | 28 | Coverage or domain checks prevent a conclusion. |
| All checks hold | 0 | No edit in this set qualified. |

With Node.js 20+, try the two offline checks in a trusted checkout.

```sh
node benchmarks/contract_lab.mjs
node benchmarks/contract_mutations.mjs
```

The [interactive check](../benchmarks/contract_lab.mjs) compares the displayed totals with the two models. The [table calculation](../benchmarks/contract_mutations.mjs) verifies the [62 recorded edits](../benchmarks/contract_mutations.csv). These checks apply to the coupon example. They share the same business rule, so agreement cannot reveal a missing requirement.

**Optional preview.** The [Python checker and database walkthrough](https://github.com/bhaskar4006/engineering-factory/blob/b3ecaee32b82229c37cf83df06ef8a547291be8d/docs/contracts.md) add a way to check another finite model and to pin a reviewed target by its SHA-256 digest. They are available in the [preview branch](https://github.com/bhaskar4006/engineering-factory/pull/1). Use the checkout instructions there to try those commands.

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

List the assumptions behind each indivisible operation. Check that the actual implementation enforces them. A proof of safety applies to the finite model only. It cannot establish eventual completion, availability, timing, optimality or equivalence to application code. A terminal state can be intentional. For distributed protocols, unbounded data or progress guarantees, use a suitable specialist tool and review the model with a peer.

[One goal per project](sessions.md) · [Explore alternatives](iterations.md) · [Review by risk](review.md)

## Further reading

The separation between the proposed solution and a fixed target follows an idea from Meta's [AutoFormBench paper](https://github.com/facebookresearch/autoformbench/blob/main/paper.pdf) and [evaluation guide](https://github.com/facebookresearch/autoformbench/blob/main/harbor/README.md). AutoFormBench supplies expert-reviewed mathematical statements and checks Lean proof submissions independently. A formal statement can still miss the human intention. [Lean Kernel Verify](https://github.com/facebookresearch/lean_kernel_verify) illustrates the importance of distinguishing a negative result from uncertainty. This toolkit uses a small finite-state checker and ordinary application tests. It contains no Lean proofs or benchmark tasks. For larger systems see [TLA+](https://lamport.azurewebsites.net/tla/tla.html).
