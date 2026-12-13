# What if AI tested its own ideas?

**A simple way to build software with AI starts with two questions. What should improve? What must never break?**

Engineering Factory is an open-source toolkit that helps teams explore ideas, test what works and follow a change into production. You can use the pattern with any codebase, even without installing a skill.

## One goal, one conversation

> “Apply a coupon only once, even if checkout retries. Keep other coupons working. Fix it and run the tests.”

Give that goal to Codex, Claude Code or Kiro. Where supported, the assistant sends two agents to investigate in parallel. One traces the price calculation. The other looks for failure cases. Only the coordinator edits, and only when asked.

While checkout runs, give shipping a separate session. Ask whether retrying delivery could lose an order. Each project gets its own Git worktree, a working folder with a separate branch.

## Can the test itself be wrong?

A $5 coupon should bring a $30 cart to $25. Two requests arrive together. Both read “unused.” Both subtract $5. The cart shows $20.

“Never apply a coupon twice” sounds right. But a checkout that refuses every coupon passes that test.

A reviewer can set the rule and a required success example first. AI can change its proposed solution. A separate checker can reject any proposal that changes the agreed rule.

For critical changes, formal verification goes further. A model checker explores every reachable situation in a precise, simplified description of the system. Here it finds the four steps that break checkout. Checking and applying the discount in one indivisible operation keeps the rule true in all nine states of the revised model.

![A guarded write gives six correct totals. Separate steps give two. Disabling coupons gives zero.](images/check-the-contract.png)

A second check tried 62 small changes to the model. Thirty still satisfied “never twice” and failed a required customer example.

The proof covers the model. Two SQLite connections then replayed all six ways to order the reads and updates. The fix returned $25 every time. Your checkout still needs its own database test.

## Let AI propose the next experiment

Suppose a team waits too long for tests. Can they finish sooner with the same machines, without skipping a check?

AI can invent a way to divide the work. In the optional build experiment, a separate program scores it. With approval, AI can use the results to propose a second approach. The program tests the best qualifying idea on fresh examples.

Feedback shapes the next idea. The team controls the budget and decides what ships. A routine fix can stay as simple as a failing test and a small correction.

## How long should you explore?

The secretary problem is a hiring puzzle. Candidates arrive in random order. Each decision is final. To maximize the chance of hiring the best person, observe a first group, then pick the first new candidate who beats everyone seen so far.

As the pool grows, the optimal fraction to observe approaches 1/e, about 37%. The factory borrows that fraction for larger experiments. With room for ten options, it rounds up to four distinct ideas before narrowing the search. Retries don’t count.

![With 1,000 candidates the best cutoff is 368. Software can revisit an earlier option.](images/when-to-choose.png)

Software lets you keep an early winner. The fraction is a starting point. It can’t guarantee the fastest solution.

## Follow the release to the customer

Map affected services, plan parallel work, compare tests and route risky changes to a peer. A read-only watch can follow each tracked push through checks, merge and deployment while it runs.

Then try checkout again. Is the total right? Is it still fast? Leaders can review delays, rework and costs alongside those answers. A monthly review can turn one recurring problem into the team’s next experiment.

## When a speedup disappears

A separate simulation compared 40 ways to schedule tests. The winner cut typical build time by 8.07% on fresh examples when estimates left out setup time.

When estimates included setup, the same idea counted it twice. Typical builds took 5.08% longer. The recommendation was to keep the current schedule and test the alternative alongside it first.

![Median build time improved by 8.07% with missing setup time, then regressed by 5.08% with accurate estimates.](images/test-the-assumption.png)

**What should an AI assistant have to prove before its next change reaches a customer?**

[Try Engineering Factory](https://github.com/bhaskar4006/engineering-factory) · [Set up one project](sessions.md) · [Use the pattern without skills](pattern.md)

---

## Try the examples

[How the coordinator works](images/goals.png) · [Replay the checkout](contracts.md) · [Test the rule with 62 changes](contracts.md#challenge-the-model) · [Research with AI](ai-research.md) · [Replay the hiring puzzle](iterations.md#compare-with-the-secretary-problem) · [Read the simulation data](../examples/iterations/ci/results.json) · [Track delivery](pipeline.md)

[Sources and acknowledgments](appendix.md) · [Formal methods](contracts.md#further-reading)

[Download the PDF](engineering-factory.pdf) · [Article text](ideas.txt) · [Download the three figures](figures.md)
