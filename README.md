<p align="center">
  <a href="docs/tutorial.md"><img src="docs/images/what-if-ai-tested-its-own-ideas.png" width="690" alt="Engineering Factory. What if AI tested its own ideas? One of several paths loops back for a test and reaches a check mark."></a>
</p>

<p align="center">
  Eight agent skills for <a href="docs/claude-code.md">Claude Code</a>, <a href="docs/codex.md">Codex</a> and <a href="docs/kiro.md">Kiro</a>.<br>
  Give AI one goal. It compares designs, looks for ways they could fail and shows you the evidence.
</p>

<p align="center">
  <a href="examples/welcome/README.md">Try the demo without installing</a> ·
  <a href="#ask-your-agent-to-set-it-up">Install in your project</a> ·
  <a href="docs/tutorial.md">Guided practice</a> ·
  <a href="docs/README.md">All guides</a>
</p>

Every engineering team has a few ideas saved for a quiet afternoon. The afternoon rarely comes.

Software engineering has always been a journey of curiosity. We imagine possibilities, experiment, learn from failures and gradually discover better ways of building things.

AI has made writing code remarkably faster. Imagine extending that same capability to the entire journey of discovery.

It begins with [`factory-goal`](docs/tutorial.md#2-give-the-coordinator-one-goal).

A developer describes an intention, the desired outcome and the promises the software must keep. The solution is deliberately left open.

An early idea stays in the running while the team tests others. That freedom to go back changes [how we decide when to stop exploring](#adaptive-stopping).

The more ideas we try, the easier it is for one to get lucky. Choose one finalist, give it and the current version the same fresh work, and check whether the gain holds. [Try the comparison in two commands](docs/confirmation.md).

<a name="choose-your-setup"></a>

## Ask your agent to set it up

Open your project in Claude Code, Codex or the regular Kiro agent. Paste this into a normal chat.

```text
Use https://github.com/bhaskar4006/engineering-factory and read INSTALL.md.
Install only the coordinator for my current assistant in this project.
Preview the files, add only what’s missing, stop on conflicts and verify.
Leave my code and settings alone. Show me the first prompt.
```

Setup requires Git, Python 3.11+ and permission to run commands and write files on macOS or Linux. The [installer](INSTALL.md) adds the coordinator to this project only. It leaves existing files, permissions and hooks alone.

Reopen the project in a fresh session. Try one read-only request in chat.

Claude Code or Kiro

```text
/factory-goal Read one test and the code it covers. Find a case it might miss. Give me the input, the expected result and the evidence for it. No edits or test runs.
```

Codex

```text
$factory-goal Read one test and the code it covers. Find a case it might miss. Give me the input, the expected result and the evidence for it. No edits or test runs.
```

The answer should cite the code and distinguish predictions from test results. If the case matters, ask the coordinator to write the test and run it before proposing a fix. The coordinator edits only on request.

[Install from a terminal](INSTALL.md#try-the-commands-yourself) · [Use plain prompts instead](docs/tutorial.md#use-any-other-harness) · [Instructions for agents](llms.txt)

## Try it in two minutes

Run the practice setup in a terminal on macOS or Linux with Git and Python 3.11+. The checkout tests use Node.js 20+. Your own application can use any language.

```sh
git clone https://github.com/bhaskar4006/engineering-factory.git
cd engineering-factory
python3 -B practice.py --client codex
```

Use `--client claude` or `--client kiro` for those tools. Setup prints two temporary folders and a prompt for each. It starts no model or tests.

Follow the [guided exercise](docs/tutorial.md#2-give-the-coordinator-one-goal) or use the practice prompt below.

<details>
<summary>Show the optional practice prompt</summary>

Open the printed checkout folder in your assistant. Send this in chat. In Claude Code or regular Kiro, change the first `$` to `/`.

```text
$factory-goal Fix checkout. A valid $5 coupon takes a $30 order to $25. Retrying it leaves the total at $25. Keep other coupons working. Add and run local tests.
```

Two existing tests pass even with the bug. A new test should catch the second discount, then pass after the fix. Ask to see the failure, the change and the rerun.

</details>

## One goal, eight skills

When your assistant supports parallel agents, one researches alternatives while another looks for a case that could break them. Both work read-only. The coordinator brings their findings back to one conversation. If it works alone, it should say so.

<p align="center">
  <a href="docs/tutorial.md#open-the-instructions"><img src="docs/images/eight-skills.png" width="470" alt="One goal. Eight skills. A coordinator asks a researcher to find alternatives and a tester to find counterexamples. One editor tests the change. Choose Goal, Grill, Map, Research, Design, Build, Review or Monitor as needed."></a>
</p>

Start with `factory-goal`. The full checkout includes seven optional skills you can invoke separately. [See what each one does](docs/tutorial.md#open-the-instructions) and [which ones you can install](INSTALL.md#when-you-want-more).

For parallel projects, use one session per goal. [Herdr](docs/herdr.md) is the preferred terminal. Your usual terminal or editor works too. [Try two projects](docs/parallel-work.md) or [isolate two changes with Git worktrees](docs/worktrees.md).

## Adaptive stopping

In the classic [secretary problem](docs/math.md#where-does-the-37-rule-come-from), you can’t return to a candidate you passed over. In software, you can save the best working idea and come back to it. That’s called recall.

The Factory borrows the 37% rule from optimal stopping to decide when to narrow a search. By default, a planned search uses its full budget. When trials are expensive, add `Budget 10 options. Stop after 3 misses.` to a research request.

Explore four distinct options first. Then count each new option that fails to beat the best qualifying result. A better result resets the count. After three consecutive misses, stop and check the leader on fresh cases. If nothing qualifies by trial ten, keep the original.

We [compared 40 settings](benchmarks/recall/README.md#how-we-tuned-the-rule), then tested a ten-trial plan with just one miss allowed on 2,000 fresh simulations. It averaged 5.08 trials versus 23.98 for a 40-trial plan that waited for the next improvement after trial 15. That saved 78.8% of search trials, with 11 fewer validation passes. Early stopping stays optional.

[Compare the three approaches](docs/README.md#what-the-experiment-found) · [Try it in chat](docs/portable.md#plan-an-experiment) · [Replay a search](benchmarks/recall/README.md#replay-a-search)

## Give the winner a fair test

In a [replay of public CI histories](benchmarks/evolution/README.md), a promising rule appeared to catch failures much earlier. Two projects with just seven failed builds explained almost the entire gain. The existing rule did better on a separate Google history. We kept it.

For noisy metrics, choose a worthwhile gain and reserve independent pairs before testing the finalist. If 12 of 16 pairs must beat the target, the fifth miss makes success impossible. You can stop measuring then. A positive result still needs the full batch and every required check. [See the math](docs/math.md#why-wait-for-the-whole-batch) or [try it locally](docs/confirmation.md).

We [checked all 65,536 possible sequences of wins and misses](benchmarks/evolution/README.md#save-effort-on-losing-attempts). Stopping losing attempts early never changed which candidates advanced. When each independent pair had a 50% chance of beating the target, the expected number of pairs fell from 16 to 9.9, a 38.1% reduction.

My biggest takeaway is that the next frontier of autonomous engineering is teaching AI when to trust its own discoveries. The Factory now takes a measurable step toward that goal.

<a name="what-if-ai-had-to-show-its-work"></a>
<a name="take-it-to-a-real-project"></a>

## From intent to outcome

| Decision | Try it in the Factory |
|---|---|
| What to build | [Define a goal](docs/spec.md) and [map the packages](docs/meta-repo.md) that depend on the behavior. |
| How long to explore | Give `factory-goal` or `factory-research` an [optional budget and stop rule](docs/portable.md#plan-an-experiment). Skip the search for a routine fix. |
| Which idea to keep | In the [automated research loop](docs/ai-research.md#run-a-separate-experiment-automatically), AI revises a proposal while a separate evaluator keeps the scoring rule fixed. |
| What could break | Use [formal verification](docs/contracts.md) to check an invariant in a model. Use [risk-based review](docs/review.md) to focus peer attention. |
| Did the change help? | [Track the release](docs/pipeline.md) and ask `factory-monitor` to explain a saved report. [See a deployment succeed while requests exceed the latency limit](docs/tutorial.md#monitor). |

When comparing performance, use [paired comparisons and holdout testing](docs/math.md#did-the-team-really-save-time). The median describes a typical result. Variance measures the spread. No trial count guarantees convergence. [Sensitivity analysis](docs/math.md#why-did-the-same-change-make-builds-slower) shows when a change in assumptions reverses the decision.

People decide what ships. The [2027 vision](docs/why.md#the-2027-vision) is more time for discovery as AI takes on more of the work through deployment and monitoring.

## Where to find things

[Start here](docs/README.md) · [CLI reference](tools/README.md) · [Examples](examples/README.md) · [Benchmarks](benchmarks/README.md) · [Run the tests](tests/README.md) · [Research and credits](docs/appendix.md) · [MIT license](LICENSE)

## Help improve Engineering Factory

If this helped you find a missing test or make a better decision, star the repository to find it again. If an assistant missed something, [share a small example using made-up data](https://github.com/bhaskar4006/engineering-factory/issues/new?template=feedback.md) or [contribute a test](.github/CONTRIBUTING.md).
