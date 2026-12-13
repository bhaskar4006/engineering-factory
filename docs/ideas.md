# A simple way to build better software with AI

**Start with a moment your customer would recognize.**

Imagine ordering dinner on a train. You tap “Apply” on a \$5 coupon for a \$30 order. The train enters a tunnel. The screen freezes. When the signal comes back, you tap again.

> **What should the receipt say?**

\$25. A customer can tell you that. A designer can show it. An engineer can turn it into a test.

That shared answer is a tiny **specification**. It gives a person and an AI assistant the same way to judge a solution.

## Agree on the goal before the design

Start with the question that could change the design. Do two taps mean two discounts, or one customer trying again? For this coupon, the team agrees on one use per order. That’s **goal alignment**.

The whole brief can fit in one message.

> Apply a valid \$5 coupon to a \$30 order. The total should stay at \$25 after a retry. Other coupons must still work. Show how the old behavior fails and test the fix.

## Give AI two different jobs

One assistant suggests disabling the button after the first tap. That sounds sensible. A second investigator asks, “What if the phone retries the request on its own?”

That question changes the design. A disabled button helps the shopper. The store still needs to prevent a second discount.

### Run the research in parallel

Ask one researcher to trace the price and another to find a case that breaks the proposal. Have each report before seeing the other’s answer. Two agents can share a blind spot. One coordinator checks the claims with a test, then makes the edit.

![One goal splits into two independent questions, then reunites in one test and one change.](images/research-in-parallel.png)

### Write the decision once

For a small fix, keep the goal, decision, reason and test in the issue. For money or shared designs, keep a durable product decision record (PDR) or architecture decision record (ADR). Link it once. Give each agent the context it needs.

A **token** is a piece of text a model processes. Suppose two agents each need a 250-token brief. Sending 500 tokens instead of two 1,000-token documents cuts that input by 75%. Measure the full run separately.

## Build locally and try to break it

Both requests read “coupon unused.” Each then subtracts \$5 from the current stored total without checking again. Dinner costs \$20. That’s a **race condition**. The result depends on timing.

Reproduce that mistake in a local test. Keep a second test showing that a valid coupon works. Disabling every coupon would pass “never apply twice.” The customer would pay \$30.

What you want is **idempotence**. Repeating the same request has the same effect as making it once. Think of pressing the elevator button again. You still want one elevator.

![A guarded update gives six correct totals. Separate steps give two. Disabling coupons gives zero.](images/check-the-contract.png)

### Let evidence score the attempt

Run the project’s own tests. Make the smallest fix. Rerun the original tests and the wider suite. Compare which tests passed. A score of 9 out of 10 can hide a regression when one new pass replaces an old one.

This is **self-evaluation** with a fixed scoring rule. Let AI revise its answer after a failure. Keep tests under separate control. Reject a regression even if the total score rises.

## Could the rule ever break?

A routine fix may need only the usual tests. Money deserves a harder question. Can a coupon ever reduce the same order twice? The rule “at most once” is an **invariant**. It must hold at the start and after every step.

A test follows a path you choose. **Finite-state model checking** is a form of **formal verification**. Write down a small model of the system and its allowed steps. A checker can examine every reachable state.

It can also show a **counterexample**, the sequence that breaks the rule.

> A reads unused. B reads unused. A applies \$5. B applies \$5.

### Make the check and the change indivisible

Use an **atomic update**. Check the coupon and apply the discount in one operation so a second request cannot slip in between.

The rule held in all nine reachable states of the revised model. The proof covers that model. A teammate can test the storage operation in parallel. In this exercise, two SQLite database connections replayed all six orders of the reads and updates. All six totals were \$25.

A reviewer can set the rule and required examples in advance. The checker can reject a proposal that weakens the rule. Someone still needs to ask what the model leaves out.

To test the checks, try **mutation testing**. Deliberately change one thing at a time. Of 62 edits to this model, 30 still satisfied the safety rule and failed a required example.

## Let AI propose the next experiment

The checkout fix is ready. The team is waiting for tests. One machine is still busy while three sit idle. How could everyone get an answer sooner with the same machines and every check still running?

AI might suggest starting the longest tests first. That’s a **hypothesis** you can test. Replay earlier builds and compare with today’s schedule, the **baseline**. Show the assistant which runs slowed down. Invite a revision. Reserve fresh examples, the **holdout**, for the best qualifying idea.

That’s **automated research**. Each result informs the next proposal. People set the rules, budget and stopping point.

### The 37% rule and optimal stopping

The **secretary problem** is a hiring puzzle. You know how many candidates will arrive. Their order is random. You can rank only the people you’ve seen. Each decision is final. How can you maximize your chance of hiring the best person?

Use the first group to learn what good looks like. Then pick the first person who beats everyone so far. This is **optimal stopping**. As the pool grows, the best fraction to observe converges to **1/e**, about 36.8%.

![With 1,000 candidates, observing the first 368 maximizes the chance of picking the best. Engineering experiments can revisit old ideas.](images/when-to-choose.png)

## How much exploration is enough?

In software you can keep an early winner. Borrow the hiring rule as a **heuristic**, a useful starting point. The mathematics gives no guarantee that the code will be optimal.

Reserve time for retries and a final test. At five seconds a trial, 160 seconds of search time buys 32 options. With 185 seconds you can try 37. Pick the budget before starting.

The **exploration–exploitation trade-off** is a choice between trying a different approach and improving one that already works. One practical rule is to spend the first 37% exploring widely, rounding up. That’s 12 of 32 or 14 of 37.

![With 10, 32 or 37 distinct trials, explore broadly for 4, 12 or 14. The remaining trials refine promising approaches.](images/exploration-budget.png)

For a full search, finish the agreed number of distinct options before declaring no winner. Repeating an idea tests reliability. It never adds a new option. If a safety or cost limit stops the search, report it as incomplete.

### Review through different lenses

Will customers get the right total? Ask about **time complexity** and **space complexity**. Scanning n items takes roughly twice as long when n doubles. That’s O(n). A single running count uses constant extra space, O(1). What if requests overlap, time out or fail halfway through? How would you recover?

## Who should review the change?

A typo on a receipt and a change to the amount charged can both be one line of code. They deserve different reviews.

A **risk matrix** rates likelihood and impact from 1 to 3. Multiply them to prioritize work. A label might score 1 × 1. A possible double charge might score 2 × 3. These are **ordinal** ratings. They rank concern without measuring the probability of failure.

![A failed check stops the change. Critical or uncertain effects need a peer. A narrow low-risk change may qualify for an author decision.](images/review-by-risk.png)

Stop on a failed check. Ask an independent peer to review changes involving money, permissions, shared state, difficult rollbacks or unclear effects. A score cannot override those rules.

With complete evidence, policy may let the author approve a reversible wording fix. A team could separately preapprove a narrow automated change such as reproducible formatting. These examples leave the merge with a person.

### Observe what customers received

Match the change to the deployed version. Try checkout over a weak connection. Is the receipt right? Measure **p95 latency**, the time within which 95% of requests finish. Track review wait, rework and cost per verified change. Once a month, pick one bottleneck to improve.

## Take the pattern to your next project

For teams starting in January 2027, the best advice from this December 2026 review is simple. Give AI room to explore. Keep the checks independent.

**Engineering Factory** puts those ideas into practice. Give Codex, Claude Code or Kiro a goal. Where supported, two agents investigate in parallel. One coordinator edits on request.

Open another session for your next project. Git worktrees give each task its own folder. Agree on file ownership when sharing a repository.

The toolkit maps dependencies, compares test results and follows a push through deployment while its monitor runs. Its AI scheduling experiment can evaluate a proposal and one approved revision.

### What happened to the slow tests?

A simulation compared 40 scheduling ideas. On 40 fresh builds, the winner took 8.07% less time at the **median** when estimates left out setup. The median is the middle of the sorted percentage changes.

When estimates included setup, the same idea counted it twice. Builds took 5.08% longer at the median. Testing what happens when an assumption changes is **sensitivity analysis**.

![The same scheduling proposal improved median time by 8.07% with missing setup time and worsened it by 5.08% when estimates included setup.](images/test-the-assumption.png)

The recommendation was to keep the current schedule. Now the team knew when the idea could backfire.

**What’s the \$25 receipt for your next feature?**

[Explore the Factory workflow](../README.md) · [Start with the pattern](pattern.md) · [Open a project session](sessions.md)

## Try it with your team

1. [Step through the checkout failure](contracts.md) and find a request order that breaks the rule.
2. [Set an experiment budget](iterations.md) and [give an assistant a research question](ai-research.md).
3. [Review the evidence](review.md), [trace the release](pipeline.md) and check the result a customer sees.

[Download the illustrated PDF](engineering-factory.pdf) · [Copy the article](ideas.txt) · [Get the images and short posts](figures.md)

---

## Appendix · How to check the numbers

### Optimal stopping and the number e

For N candidates in random order with no ties, observe r of them. With no second chances, the chance of picking the best is (r/N) × (1/r + 1/(r+1) + ... + 1/(N-1)) for 0 < r < N. For ten, the best cutoff is three. In the **limit**, r/N approaches 1/e, where e is about 2.71828. The software rule rounds 37% of ten up to four.

### Paired comparisons and confidence intervals

A **paired comparison** uses each of 40 fresh simulated builds twice, once for each schedule. Calculate 100 × (old time - new time) / old time. A 100-second build that falls to 92 seconds improves by 8%. Sort the 40 percentages. Average positions 20 and 21 for the median.

Positions 14 and 27 gave 5.96% to 9.94%. This sign-based **confidence interval** has about 96.15% **coverage** if the paired percentages are independent, identically distributed and continuous. Over many comparable samples, that fraction of intervals would contain the population median. It gives no guarantee for a different workload.

The setup-time sensitivity check reused the builds. It tests an assumption. An independent **replication** would require new data.

### Which ideas are implemented?

The planner supports 2 to 40 options. The 40-schedule simulation uses an algorithmic search. AI proposals are separate. The narrow review screen uses evidence and risk categories. The numerical matrix illustrates a team discussion. It cannot approve or merge code.

For the 62 model edits, 4 violated safety, 30 failed a required example and 28 gave incomplete evidence. Incomplete evidence leaves a question open. It cannot establish a bug.

[Work through the math](math.md) · [Change the assumptions](math.md#how-to-check-a-speedup) · [See the 62 model edits](contracts.md#challenge-the-model) · [Inspect the simulated timings](../examples/iterations/ci/results.json) · [Reproduce the experiment](iterations.md#try-37-distinct-schedules)

## Appendix · Ideas and sources

**Design and the written decision.** Mike Helmick’s design-process, Spec Kit, OpenSpec, Backstage and Pact. Keep one decision and trace the callers that depend on it. [Research notes](spec-research.md) · [Related work](agent-references.md)

**Independent work and verification.** Cole Medin’s AI Software Factory and Archon, OpenAI Symphony, GitHub Copilot, Ether, Superpowers, Aider and OpenHands. Separate ownership, workspaces and checks. [Research notes](research.md) · [Related work](comparison.md)

**Experimental design.** Karpathy’s autoresearch and AutoResearch’s AutoRA separate the proposal, measurement and evaluation. The scheduling examples are local experiments. [Research notes](appendix.md) · [Related work](iterations.md)

**Formal verification.** Meta’s AutoFormBench, Lean Kernel Verify and ATLAS. Hold the target fixed, check assumptions and report uncertainty. This example uses finite states. [Research notes](contracts.md#further-reading) · [Related work](appendix.md#what-a-proof-can-tell-you)

**Mathematics and statistics.** Thomas Ferguson’s history of the secretary problem, the exact cutoff and the sign-based interval for a median. The classic theorem has specific assumptions. [Research notes](appendix.md#mathematics-statistics-and-team-design) · [Related work](iterations.md#compare-with-the-secretary-problem)

**People and delivery.** Stanford’s DreamTeam study, DORA, SPACE, METR and field experiments. Measure team outcomes, limit simultaneous changes and check the release. [Research notes](research.md#why-measure-the-whole-change) · [Related work](pipeline.md)

[Full acknowledgments](appendix.md) · [Checks and limitations](validation.md)
