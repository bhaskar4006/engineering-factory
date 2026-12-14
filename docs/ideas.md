<p align="center">
  <a href="tutorial.md"><img src="images/what-if-ai-tested-its-own-ideas.png" width="560" alt="What if AI tested its own ideas? A coordinator sends one goal to a researcher and a tester, then returns one result."></a>
</p>

# What if AI tested its own ideas?

**What should improve? What must never break?** Two questions can teach an AI assistant how to check its own work.

Imagine ordering dinner on a train. You tap “Apply” on a \$5 coupon for a \$30 order. The train enters a tunnel. Your phone freezes. When the signal returns, you tap again.

What should the receipt say?

**\$25.** A shopper, an engineer and a business leader can all agree on that number. Now the AI assistant has something more useful than “fix checkout.” It has a way to tell when its idea is wrong.

## 1. Set up a place to work

Think of a terminal as a desk. [Herdr](herdr.md) is the preferred terminal for this lesson because each project can have its own tab. Your usual terminal also works.

On macOS or Linux with Homebrew, run `brew install herdr` once. You can also get the [official release](https://github.com/herdrdev/herdr/releases). In your terminal, type these two lines.

```sh
herdr --version
herdr --session factory
```

The first line checks the installation. The second opens or reconnects to a workspace called `factory`.

Now choose your **coding harness**. That’s the app that connects an AI model to your files and tools. The pattern works with any harness. [Engineering Factory](../README.md) is one open-source implementation with ready-made skills for **Codex, Claude Code and Kiro**.

Already in your own project? An assistant with terminal and write access can [install and check the coordinator](../INSTALL.md) for you. Ask it to follow the Factory’s INSTALL.md for this project and client, preserve existing files and stop on conflicts. Reopen your project to find the command.

For a practice run, go to a folder where you keep projects. You’ll need Git and Python 3.11+. The checkout exercise uses Node.js 20+. Your own project can use any language.

```sh
git clone https://github.com/bhaskar4006/engineering-factory.git
cd engineering-factory
python3 -B practice.py --client codex
```

Use `claude` or `kiro` in the last line if that’s your assistant. You’ll get two practice folders. The setup runs locally without calling a model. In the folder marked **Checkout**, start `codex`, `claude` or `kiro-cli --v3`. You can also open the folder in Kiro IDE.

## 2. Give one goal to one conversation

A **skill** is a reusable set of instructions. An **agent** is an assistant that can take an assignment. The [factory-goal skill](tutorial.md#2-give-the-coordinator-one-goal) coordinates the work for you.

Paste this in Codex chat. For Claude Code or the regular Kiro agent, change the first `$` to `/`. With another harness, omit the command name and use the request itself.

```text
$factory-goal Fix checkout. A valid $5 coupon takes a $30 order to $25. Retrying it leaves the total at $25. Keep other coupons working. Add and run local tests.
```

Here’s the trick. Give two people the same proposed solution and they may make the same mistake. Give them different questions.

One investigator traces how the price changes. Another asks, “What if the phone retries the request without a second tap?”

Disabling the button suddenly looks like half a fix.

![One coordinator assigns two questions. One researcher traces the calculation and another tries to break it. One writer checks the result.](images/research-in-parallel.png)

This is **parallel research**. When supported, the coordinator sends out two read-only assignments. It checks their claims, then one writer makes the requested edit. If the client works alone, it should say so.

Want to start the second project? Press **Ctrl+B**, release, then **c** in Herdr. Open the printed **Orders** folder in another assistant session. Ask whether a retry can lose an order. Leave that investigation read-only. You manage a goal per project. The assistant manages the assignments.

For a real project, run `python3 -IB session.py ../shop --client codex` from the Factory folder. Replace `../shop` with your own Git project. Check the preview before adding `--open`. This creates a [worktree](sessions.md), a separate folder and branch for the change, and starts the client.

## 3. Let the example teach the design

Before writing code, [factory-grill](tutorial.md#3-ask-the-question-that-changes-the-design) can ask the question that changes the answer. Is a coupon good once per customer, once per order or once per button press?

Let’s choose once per coupon ID per cart. That’s **goal alignment**. A second valid coupon must still work. Now someone can test both halves of the agreement.

The practice project already has two passing tests. Neither tries the same coupon twice. Ask for that third test and the old code gives \$20. Fix the mistake and the same test gives \$25.

Run `node coupon.test.mjs` in the temporary checkout. Look for the new passing case and both original cases. A total of three passes tells you less than the names of the three tests.

Press an elevator button twice and you still want one elevator. Mathematicians call this **idempotence**. Write the cart as `x` and the action “apply this coupon” as `f`. Then `f(f(x)) = f(x)`. Doing it twice gives the same result as doing it once.

For a small change, capture the goal, decision, reason and test once. When a choice affects money or many teams, keep a **product decision record (PDR)** or **architecture decision record (ADR)** and link to it. Give each agent the part it needs. Two 250-token briefs use 500 input tokens. Two 1,000-token documents use 2,000. The saving on that input is 75%. Measure the rest of the run before claiming a cost saving.

## 4. Choose a specialist when you need one

The coordinator is enough for most first attempts. For a narrower question, open the full Factory checkout. The disposable practice folders carry only the coordinator. Use these skills one at a time. Each answers a different question.

**Who else depends on this?** [factory-map](tutorial.md#map) reads an approved map of the change. A **dependency graph** is like a map of train stations. If a station closes, which routes are affected? For several codebases, a [meta-repository](meta-repo.md) can hold just that map, the owners and the location of each test.

**What else could work?** [factory-research](tutorial.md#research) can propose an idea, look for a way it could fail and revise the proposal using evidence. In the Orders exercise, ask whether retrying only failed messages could lose one.

**What is the smallest safe change?** [factory-design](tutorial.md#design) sketches the plan and how to undo it. [factory-build](tutorial.md#build) can use a few selected files to propose an edit and a test in chat. You can inspect the proposal before authorizing implementation.

In Claude Code, each specialist has a role. A [requirements coach](../.claude/agents/factory-requirements-coach.md) asks about the coupon limit. A [context mapper](../.claude/agents/factory-context-mapper.md) finds affected packages. A [researcher](../.claude/agents/factory-researcher.md) challenges the idea. A [design reviewer](../.claude/agents/factory-design-reviewer.md) checks the plan. A [candidate writer](../.claude/agents/factory-candidate-writer.md) proposes code. An [evidence reviewer](../.claude/agents/factory-evidence-reviewer.md) examines the results.

[Codex](../AGENTS.md) uses project skills. Kiro’s optional [factory-guide](../.kiro/agents/factory-guide.json) helps with planning. Use Kiro’s regular agent for all eight skills. [Find the matching commands for your assistant](tutorial.md#open-the-instructions). For proposals in your own project, [a portable builder](tutorial.md#optional-skills-for-your-own-project) reads only the files you select.

## 5. Test the test

Imagine an assistant “fixes” the coupon by refusing every discount. It passes “never apply twice.” The customer pays \$30.

A passing test can tell the truth and still miss the point.

Keep the rule and the required success example separate from the proposed fix. Let the AI score its attempt against those fixed checks and try a revision. This is **self-evaluation**. A new success cannot erase a lost test. That feedback can improve the next attempt without giving the assistant control over its own approval.

Try `python3 agent.py demo --out runs/improve` in the Factory folder. In this [supervised coding exercise](agent.md), the second suggestion fixes one name but breaks another. Its score stays level. It loses because a working case disappeared. Three scripted proposals let you see the rule in action with real tests and no model calls.

Now make the problem harder. In a real store two requests may arrive together. Both read “coupon unused.” Each subtracts \$5 from the current stored total without checking again. That **race condition** depends on timing. The practice cart only covered one request after another.

For a critical rule, use **formal verification**. Write down a model of what can happen and a promise that must always hold. Here the promise, or **invariant**, is at most one use per coupon and order.

A **finite-state model checker** follows the possible steps. It can return a **counterexample**.

> A reads unused. B reads unused. A applies \$5. B applies \$5.

An **atomic update** checks and applies the coupon in one operation. In this small model, all nine reachable states satisfy the rule. The proof covers the model. We still need to check the real storage system.

Two requests each take two turns. Choosing which two of four turns belong to A gives six orders, written **C(4, 2) = 6**. Two SQLite connections replayed all six. The separate check and update gave two correct totals. The guarded update gave six.

![Six correct totals for an atomic update, two with a separate check and none with every coupon disabled.](images/check-the-contract.png)

[Try both versions](contracts.md) with `python3 -IB contract.py demo` and `python3 -IB examples/contracts/replay.py` in the Factory folder. The counts describe possible schedules. They do not tell us how often a failure will happen in production.

## 6. Give AI room to invent the next experiment

The receipt is right. Now the team is waiting for tests. One machine is busy while three sit idle. What could finish the same work sooner, with the same machines and every test still running?

Let the assistant suggest a **hypothesis**. It might start the longest tests first. Compare the idea with today’s schedule, the **baseline**. Give the assistant the slow cases and ask what it would change. Save a fresh group of examples, the **holdout**, until you have chosen a candidate.

That’s the useful part of **automated research**. A result changes the next proposal. People set the target, budget, safety limits and stopping rule. In the [AI research example](ai-research.md), the assistant proposes a test and can revise its idea once. You run the experiment. Its [scheduling simulation](iterations.md) can test many options locally without model calls.

### Why 37%?

Imagine interviewing ten people for one job. They arrive in random order. You can rank the people you’ve seen, with no ties. Once you say no, they’re gone. When should you choose?

This is the **secretary problem**. Watch the first three. Then choose the next person who is better than everyone you have seen. With ten candidates, that rule gives you the best chance of choosing the strongest one.

The mathematics is called **optimal stopping**. As the pool grows, the best fraction to observe converges to **1/e**, about 36.8%. Here **e** is about 2.71828.

![The probability of choosing the best candidate peaks at 368 observations in a pool of 1,000.](images/when-to-choose.png)

In software we can keep an early winner. We can also learn from a failure. So we borrow the fraction as a **heuristic**, a starting point for deciding how widely to explore. There is no theorem saying the code becomes optimal after a particular number of attempts.

For a cheap search, choose 32 or 37 distinct trials after reserving time for retries and final checks. Round the first 37% up. That gives 12 of 32 or 14 of 37 for broad exploration. Use the remaining trials to refine promising ideas. This is the **exploration–exploitation trade-off**.

![Software exploration budgets. Four of ten, twelve of thirty-two and fourteen of thirty-seven trials explore different directions.](images/exploration-budget.png)

Run `python3 iterate.py demo --budget 37` in the Factory folder. A retry is another measurement of the same idea. In a full search, finish the agreed number of distinct ideas before declaring that none worked. If a cost or safety limit intervenes, report the search as incomplete. A typo rarely needs an experiment.

## 7. Spend review time where a mistake hurts

A typo on the receipt and a change to the amount charged can both take one line. Which one deserves a second person?

Use [factory-review](tutorial.md#review) to ask what the evidence might have missed. Ask for it in a fresh, independent session. Consider the change through several lenses.

**Design and correctness.** Is there a simpler way to preserve the promise? Could a customer get the wrong price?

**Efficiency.** If the program scans every coupon, doubling the list roughly doubles the work. That’s **O(n) time**. Keeping one running count takes **O(1) extra space**. Measure latency under a representative load too.

**Reliability.** What if two updates overlap, a request times out, or one service stops halfway through? Can we recover without applying the discount twice?

A **risk matrix** can rank likelihood and impact from 1 to 3. A reversible wording fix might score 1 × 1. A possible billing error might score 2 × 3. These are **ordinal** ratings. Six does not mean six times the probability of failure.

![A failed check blocks the change. Unclear or critical effects require a peer. With evidence and permission an author can decide a low-risk change.](images/review-by-risk.png)

A failed check stops the change. Money, permissions, shared state or unclear effects deserve a peer. A human author may decide a low-risk change when policy allows. The Factory’s [review screen](review.md) uses explicit rules. It cannot approve or merge code.

## 8. Follow the receipt into production

The tests passed. Did the shopper actually receive the fix?

Track the commit through review, merge, build and deployment. A merge can create a new commit. A staging success can leave production unchanged. Match the deployed version to the evidence.

Try `python3 pipeline.py --demo --out reports/tour` in the Factory folder. Open `reports/tour/index.html` locally. Each observed change has its own history. After inspecting the sample, try `/factory-monitor reports/tour` in Claude Code or Kiro, or `$factory-monitor reports/tour` in Codex. [This skill](tutorial.md#monitor) explains the saved result once. The separate [live watch](pipeline.md) follows updates only while it runs.

Then try the original customer journey. Is the bill still \$25 after a retry? Watch **p95 latency**, the time within which 95% of requests finish. A correct checkout that takes too long can still lose a sale.

Once a month, examine one recurring delay. Compare review waiting time, rework and cost per verified change. Include the failed attempts. If ten verified changes cost \$120 in total, that’s \$12 each. Change one part of the process and check the result.

## 9. What happened to the slow tests?

In the 37-trial simulation, the very first idea looked promising. A typical build ran faster. But one build took 10.12% longer, just over the agreed 10% limit. The idea lost.

Trial 16 eventually led the search. On 40 fresh simulated builds, the selected schedule took **8.07% less time at the median** when the original estimates left out setup.

Then the team changed one assumption. What if the estimates already included setup? The same idea counted setup twice. Builds took **5.08% longer** at the median.

![A simulated scheduling improvement of 8.07% became a slowdown of 5.08% when setup was already included.](images/test-the-assumption.png)

Changing an assumption to see whether your decision survives is **sensitivity analysis**. Here it changed the recommendation. Keep the existing schedule and try the idea alongside it first.

The most useful result was learning when a good-looking idea would fail.

**What’s the \$25 receipt for your next feature?**

## Appendix · Check the numbers

**Paired comparison.** Run both schedules on the same build. Compute `100 × (old time − new time) / old time`. A 100-second build that takes 92 seconds saves 8%. Sort the 40 percentages. Average positions 20 and 21 for the **median**.

**Confidence interval.** Positions 14 and 27 in the simulation gave 5.96% to 9.94%. These positions are **order statistics**. For independent, identically distributed continuous gains, the number below the true median follows a **binomial distribution** with 40 trials and probability ½. Counting outcomes from 14 through 26 gives about 96.15% coverage. Across many comparable samples, that fraction of intervals would contain the population median.

The sensitivity check reused those builds. Independent **replication** would require new data. [Work through the math and try the worksheet](math.md).

**Mutation testing.** Change one thing in the model and see whether the checks notice. Of 62 edits, four broke safety, 30 failed a required example and 28 gave incomplete evidence. An inconclusive result is a reason to investigate. [Inspect the examples](contracts.md#challenge-the-model).

## Appendix · Learn and practice

[Start with Herdr](herdr.md) · [Try every skill and agent](tutorial.md) · [Use any harness](pattern.md) · [Find every guide](README.md)

The [research notes and acknowledgments](appendix.md) trace the ideas to Thomas Ferguson’s work on optimal stopping, Philip Stark’s statistics notes, Mike Helmick’s design process, Cole Medin’s AI Software Factory, Karpathy’s autoresearch, AutoRA, Meta’s AutoFormBench, Stanford’s DreamTeam study and other sources.

[Copy the LinkedIn text](ideas.txt) · [Download the offline kit](https://raw.githubusercontent.com/bhaskar4006/engineering-factory/main/share/engineering-factory-share-kit.zip) · [Find individual images and posts](figures.md)
