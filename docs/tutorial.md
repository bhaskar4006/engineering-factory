# Your first change with AI

Give `factory-goal` one outcome and a promise to keep. Your assistant investigates the options and looks for a way to prove them wrong. Ask for a change when you are ready to test it.

| Where you want to start | What to open |
|---|---|
| Try it here on GitHub | [Find the missing test](../examples/welcome/README.md). No setup or model required. |
| Practice on sample code | [Start the lesson below](#1-set-up-your-terminal). Work in a disposable folder. |
| Use an existing project | [Ask your agent to set it up](../INSTALL.md). Begin with a read-only investigation. |

[All guides](README.md) · [Choose a workflow](tools.md) · [Every skill and agent](#open-the-instructions)

## The lesson

A customer applies a \$5 coupon to a \$30 order. The connection drops, so they try again. The total should stay at \$25. The [two existing tests](../examples/sessions/checkout/coupon.test.mjs) pass, yet the shop can apply the discount twice.

<details>
<summary>See why the coupon ID matters</summary>

For each row below, start with the same \$25 cart after the first discount.

| Next request | [Current code](../examples/sessions/checkout/coupon.mjs) | Expected total |
|---|---:|---:|
| Retry the same coupon | \$20 | \$25 |
| Apply a different valid \$5 coupon | \$20 | \$20 |

Blocking every second discount would fix the first row and break the second. Ask one agent to trace the calculation and another to find a test that catches that mistake. Check both cases before accepting a fix.

</details>

First, reproduce that failure and repair it. Then [check a simulated release](#monitor) to see how to follow a change beyond a passing test.

## 1. Set up your terminal

Open your usual terminal or the terminal in your editor. [Herdr](herdr.md) is the preferred terminal for working on several projects in parallel.

<details>
<summary>Optional Herdr setup</summary>

On macOS or Linux with Homebrew, install it once with `brew install herdr`. You can also use the [official release](https://github.com/herdrdev/herdr/releases). Then run these commands.

```sh
herdr --version
herdr --session factory
```

Inside the workspace, check `pwd` and move to a folder where you keep projects.

</details>

Use Git, Python 3.11+ and one coding assistant you have permission to use. The practice checkout needs Node.js 20+. Your application can use another stack. A new assistant session can use model credits.

Terminal · If you have a fresh Factory clone, go into it and skip the first two lines. Substitute `claude` or `kiro` for `codex` if needed.

```sh
git clone https://github.com/bhaskar4006/engineering-factory.git
cd engineering-factory
python3 -B practice.py --client codex
```

The program prints two temporary paths and two chat prompts. It does not open your assistant. Start with Checkout. Keep the Factory checkout for the optional lessons.

## 2. Give the coordinator one goal

Open the printed `checkout` folder as a project in the client you selected. Review its files before trusting them. In a terminal, change to the printed folder and start your client. You can open the folder in an IDE too.

| Harness | Start from that folder | Prefix in chat |
|---|---|---|
| [Codex](codex.md) | `codex` | `$factory-goal` |
| [Claude Code](claude-code.md) | `claude` | `/factory-goal` |
| [Kiro](kiro.md) | `kiro-cli --v3` or Kiro IDE, regular agent | `/factory-goal` |

Chat · Use this example in Codex. For Claude Code or Kiro, replace the first dollar sign with a slash. Leave the prices alone.

```text
$factory-goal Fix checkout. A valid $5 coupon takes a $30 order to $25. Retrying it leaves the total at $25. Keep other coupons working. Add and run local tests.
```

The coordinator gives two read-only investigators separate questions when supported. One traces the calculation. The other finds a counterexample. If it works alone it should tell you. Only the coordinator makes edits, and only when asked.

[See how the two investigations fit together](images/research-in-parallel.png) or [try a second project in parallel](parallel-work.md).

Check the answer. The original [tests](../examples/sessions/checkout/coupon.test.mjs) cover a first discount and another coupon that reaches the zero floor. They miss the retry. Look for a new test that fails with \$20, then passes with \$25 and one copy of the coupon ID. Run `node coupon.test.mjs` inside the temporary checkout to check the result yourself. The original cases should still pass.

The exercise passes the updated cart to the second call. Two simultaneous database requests are a [different lesson](contracts.md). No test here moves money.

Want to work on something else while this runs? In Herdr press Ctrl+B, release, then c. Open the printed `orders` folder in a new chat and paste its investigation prompt. One project can produce a tested change while the other returns findings without edits. Use [declared file scopes](worktrees.md) if two changes share a repository.

## 3. Ask the question that changes the design

You can stop after the coordinator lesson. To learn the optional skills, open the original engineering-factory folder in the assistant. The practice folders contain only `factory-goal`. All eight commands live in the full clone.

The optional examples below use Claude Code or Kiro chat. For Codex replace the leading `/` with `$`. Each is an independent request. A skill does not start the next one.

```text
/factory-grill Shoppers sometimes tap Apply twice. Which coupon rule should we agree on before coding?
```

A good next question is “Once per order or once per customer?” Our answer is once per coupon ID per cart. Write the decision once. Add a passing example, a preserved case and a reason. Link a formal record when a shared or costly decision needs one. [Try the four-line decision](pattern.md#1-get-the-decision-right).

## 4. Choose a specialist only when it helps

<p align="center">
  <a href="#open-the-instructions"><img src="images/eight-skills.png" width="440" alt="One goal. Eight skills. A coordinator asks a researcher to find alternatives and a tester to find counterexamples. One editor tests the change. Choose Goal, Grill, Map, Research, Design, Build, Review or Monitor as needed."></a>
</p>

Pick one question. The practice files are small enough to inspect first. For commands that read files, review the exact inputs and their paths, exclude links and private material, and use an approved client. Run terminal examples in the full Factory folder. Each output directory should be new.

### Map

Who else depends on this change? Try a sample ticket. An operator prepares a small packet in the terminal.

```sh
python3 tools/spec.py demo --out reports/ticket
```

Inspect `reports/ticket/context.json`, then send only the directory in chat.

```text
/factory-map reports/ticket
```

Look for affected packages, contracts and a missing piece of evidence. A package [dependency graph](architecture.md) connects each caller to what it uses. An unlisted caller is still possible. [Build a real packet](spec.md).

### Research

Which idea could fail? Switch to the Java queue example. Inspect [the handler](../examples/java-sqs/RetryLab.java) and [queue configuration](../examples/java-sqs/template.yaml) before sharing them.

```text
/factory-research files examples/java-sqs/RetryLab.java examples/java-sqs/template.yaml -- Can retrying only failed orders lose order B? Suggest a way to test it.
```

Look for the setting that tells the queue to respect a list of failed records. Saving three orders in four attempts beats six. Saving two orders in three attempts breaks the goal. [Run the simulation with Java 17+](ai-research.md).

For a larger decision, add `Budget 10 options. Stop after 3 misses.` to either `factory-goal` or `factory-research`. The assistant plans four broad options first and keeps earlier leaders. [Walk through the stopping rule](portable.md#plan-an-experiment). Skip the budget for an ordinary fix.

If speed matters, save fresh work for the comparison. Ask the assistant to record each idea’s cost, result and worst case. Freeze one finalist. The [two-command exercise](confirmation.md) shows when there is enough evidence to discuss a change.

### Design

How small can the change be? Give the assistant the decision and limits in your own words.

```text
/factory-design A $5 coupon on a $30 cart must leave $25 after a retry. Preserve other coupon IDs and the JavaScript API. Propose a test and a way to undo the change.
```

Look for a check on the coupon ID, a retry test and a rollback. This command works from text. Compare the design with your [requirements](spec.md) before implementing.

### Build

What would the edit look like? Return to the original sample files, inspect them, then request a proposal.

```text
/factory-build files examples/sessions/checkout/coupon.mjs examples/sessions/checkout/coupon.test.mjs -- Apply a coupon ID once per cart. Preserve distinct coupons and a zero minimum total. Show the retry test.
```

This form returns a proposal in chat. [Use it with your own language](project-build.md). The earlier explicit `factory-goal` implementation request is the path for a coordinator to edit and test.

### Review

Would a passing result hide a mistake? This separate exercise uses a small greeting function. The person operating a trusted clone runs local tests with a simulated builder and reviewers.

```sh
python3 factory.py demo --out runs/hello-demo
```

Inspect `runs/hello-demo/evidence.json` and `change.diff` in that directory. In a fresh independent chat request the critique yourself.

```text
/factory-review runs/hello-demo
```

Ask what happens to a valid name with spaces. Look for a counterexample and gaps in the evidence. A critique cannot approve a change. Use [named tests](junit.md) and [risk-based review](review.md). The Factory installs no self-review hook.

### Monitor

A checkout fix has passed its tests. To finish the story, trace the change to production and look at what happened when people tried to get a receipt. This exercise uses the Factory’s synthetic PR 218. Your local practice change stays local.

In the full Factory checkout, create the delivery report. The first command also creates the private output folder.

```sh
python3 tools/pipeline.py --demo --out reports/tour
```

Open `reports/tour/index.html` locally. Inspect `reports/tour/state.json` before asking the assistant to explain it.

```text
/factory-monitor reports/tour
```

In the report, find PR 218. Its head starts with `fc281cdfc`. After the merge, the revision that reached production starts with `ab8926efa`. Deployment 33 succeeded. That tells you which release arrived. It leaves the customer experience open.

Now run the companion service check. Use a fresh folder name for both commands if `health.json` already exists. The check refuses to overwrite a receipt.

```sh
python3 tools/canary.py demo --receipt reports/tour/health.json
```

Inspect the file and ask for a separate reading. In Codex, use `$factory-monitor` in place of the slash command in both examples.

```text
/factory-monitor reports/tour/health.json
```

Expect a simulated `CONCERN` with signal `p99`. The slowest requests deserve investigation even though deployment succeeded. The receipt identifies the signal. The [service check output](canary.md#let-factory-monitor-explain-the-window) gives the measurements. A stand-alone reading cannot establish what is happening now.

Each request selects one local file. The skill never opens a sibling report, starts a watch or deploys anything. To follow a real change, a person starts the [read-only tracker](pipeline.md#watch-one-real-change), then checks the [matching service window](canary.md#use-a-trusted-local-export).

## 5. Test the idea and the test

| Question | Try it from the Factory folder | What to notice |
|---|---|---|
| Can a better score hide a broken case? | `python3 tools/agent.py demo --out runs/improve` | Three scripted proposals face real tests. A tie loses when a previously passing example fails. Inspect `runs/improve/trials.jsonl`. |
| How much should we explore? | `python3 tools/iterate.py explore --budget 37` | Explore 14 different options broadly and reserve up to 23 for refinement. A retry adds a measurement. |
| When should we stop? | [Compare two stopping rules](#compare-two-stopping-rules) | See how a shorter wait can miss a later improvement. |
| Does that budget actually run? | `python3 tools/iterate.py demo --budget 37` | A local algorithm compares 37 distinct schedules. This example uses simulated builds and no AI calls. |
| Can the critical rule break? | `python3 -IB contract.py demo` | The split update fails. A guarded update satisfies the finite model and eight required examples. |
| Does the storage example agree? | `python3 -IB examples/contracts/replay.py` | Two SQLite connections exercise all six request orders. Test your production assumptions separately. |

[Work through optimal stopping, confidence intervals and sensitivity](math.md) · [Inspect a counterexample](contracts.md) · [See the supervised implementation loop](agent.md)

### Compare two stopping rules

Keep the same ten-trial budget for both runs. From the Factory folder, try these local simulations. They use no AI calls or live pipelines.

```sh
python3 tools/iterate.py demo --budget 10 --patience 3
python3 tools/iterate.py demo --budget 10 --stop-on-record
```

Both runs explore four alternatives first. Trial 4 takes the lead. Trials 5, 6 and 7 fail to beat it.

- With three misses allowed, the first run stops at 7 and keeps 4.
- The second run waits for a new leader. Trial 9 improves on 4, so the extra two trials pay off here.

Look for `locked round` in each report, then compare the `primary` result with the stress tests. Both choices pass on fresh simulated builds. Both slow down when the time estimates are already accurate. [See why](math.md#why-did-the-same-change-make-builds-slower).

This exercise changes only the stopping rule. The [larger experiment](README.md#what-the-experiment-found) also changes the budget. Use [your own histories](iterations.md#tune-the-rule-on-your-own-work) to decide how long to wait.

## 6. Bring the pattern to your project

In your own project, [ask the assistant to install and verify the coordinator](../INSTALL.md). For a feature across projects, [give the assistant a map](meta-repo.md).

For a separate workspace, start in the Factory folder and replace `../shop` with a trusted, fully cloned Git project. Preview the working folder before creating it.

```sh
python3 -IB session.py ../shop --client codex
```

If the planned branch and folder look right, repeat the command with `--open`. It creates a worktree from the committed base, adds the coordinator and local model checker, then starts the client. Use `--prepare` for IDE setup without a launch. [See file ownership and cleanup](sessions.md). For your existing working folder, [install just the coordinator](day-one.md).

### Use any other harness

Paste the following as an ordinary prompt. If delegation is unavailable, have one assistant do the two checks separately and tell you. You can do this with a teammate too.

> Our goal is a \$25 receipt after a retry. Trace the calculation and find a counterexample. Preserve other coupons. First explain which test is missing. Wait for permission before editing. Afterward show the failure, fix, rerun and what remains unverified.

[Use the pattern without skills](pattern.md) · [See other workflows](tools.md)

## Open the instructions

A skill describes the job. A role describes who can do it and with which tools. Each link opens the source for that harness. The Codex policies specify that you choose when to invoke the skill. Choose the name on the left to return to the exercise.

| Exercise | Codex skill | Claude Code skill | Kiro skill | Claude Code role |
|---|---|---|---|---|
| [factory-goal](#2-give-the-coordinator-one-goal) | [Codex](../.agents/skills/factory-goal/SKILL.md) · [policy](../.agents/skills/factory-goal/agents/openai.yaml) | [Claude](../.claude/skills/factory-goal/SKILL.md) | [Kiro](../.kiro/skills/factory-goal/SKILL.md) | Main conversation and two read-only Explore workers where available |
| [factory-grill](#3-ask-the-question-that-changes-the-design) | [Codex](../.agents/skills/factory-grill/SKILL.md) · [policy](../.agents/skills/factory-grill/agents/openai.yaml) | [Claude](../.claude/skills/factory-grill/SKILL.md) | [Kiro](../.kiro/skills/factory-grill/SKILL.md) | [factory-requirements-coach](../.claude/agents/factory-requirements-coach.md) |
| [factory-map](#map) | [Codex](../.agents/skills/factory-map/SKILL.md) · [policy](../.agents/skills/factory-map/agents/openai.yaml) | [Claude](../.claude/skills/factory-map/SKILL.md) | [Kiro](../.kiro/skills/factory-map/SKILL.md) | [factory-context-mapper](../.claude/agents/factory-context-mapper.md) |
| [factory-research](#research) | [Codex](../.agents/skills/factory-research/SKILL.md) · [policy](../.agents/skills/factory-research/agents/openai.yaml) | [Claude](../.claude/skills/factory-research/SKILL.md) | [Kiro](../.kiro/skills/factory-research/SKILL.md) | [factory-researcher](../.claude/agents/factory-researcher.md) |
| [factory-design](#design) | [Codex](../.agents/skills/factory-design/SKILL.md) · [policy](../.agents/skills/factory-design/agents/openai.yaml) | [Claude](../.claude/skills/factory-design/SKILL.md) | [Kiro](../.kiro/skills/factory-design/SKILL.md) | [factory-design-reviewer](../.claude/agents/factory-design-reviewer.md) |
| [factory-build](#build) | [Codex](../.agents/skills/factory-build/SKILL.md) · [policy](../.agents/skills/factory-build/agents/openai.yaml) | [Claude](../.claude/skills/factory-build/SKILL.md) | [Kiro](../.kiro/skills/factory-build/SKILL.md) | [factory-candidate-writer](../.claude/agents/factory-candidate-writer.md) |
| [factory-review](#review) | [Codex](../.agents/skills/factory-review/SKILL.md) · [policy](../.agents/skills/factory-review/agents/openai.yaml) | [Claude](../.claude/skills/factory-review/SKILL.md) | [Kiro](../.kiro/skills/factory-review/SKILL.md) | [factory-evidence-reviewer](../.claude/agents/factory-evidence-reviewer.md) |
| [factory-monitor](#monitor) | [Codex](../.agents/skills/factory-monitor/SKILL.md) · [policy](../.agents/skills/factory-monitor/agents/openai.yaml) | [Claude](../.claude/skills/factory-monitor/SKILL.md) | [Kiro](../.kiro/skills/factory-monitor/SKILL.md) | [factory-evidence-reviewer](../.claude/agents/factory-evidence-reviewer.md) |

Kiro · Use the regular agent for the coordinator and the complete skill set. The optional [factory-guide](../.kiro/agents/factory-guide.json) is limited to grill, research and design. In the full checkout, `kiro-cli --v3 --agent factory-guide` selects that guide. It cannot build or delegate.

Codex · The [project instructions](../AGENTS.md) describe the main session and standalone commands. Claude Code uses [project instructions](../.claude/CLAUDE.md) and the role selected by the standalone skill. These settings describe the intended behavior. Verify what your client reports before relying on it.

### Optional skills for your own project

If you want proposals in your application, preview `python3 -IB skills.py ../shop --client claude --with-build` with a trusted project in place of `../shop`. This adds a proposal skill to the three planning skills. Follow [the installer guide](portable.md) to choose what to install. For a coordinator alone, use [the project session](sessions.md).

The portable builder reads only the files you choose and proposes a change in chat. Compare [the Codex template](../portable/codex-build.md), [Claude Code template](../portable/claude-build.md) and [Kiro template](../portable/kiro-build.md). Claude Code pairs its template with the read-only [factory-project-builder](../portable/factory-project-builder.md) role. [Try a Go example](project-build.md).

[Back to the index](README.md) · [Use the pattern](pattern.md) · [Check the installation](validation.md)
