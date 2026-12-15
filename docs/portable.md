# Project setup and privacy

[First change](day-one.md) · [Source for the installer](../skills.py)

The first step in a new project can be small. Add `factory-goal`, give it one outcome to investigate and check which files it can see. The specialist commands for delivery and review stay in the full Factory checkout. [See the two-report example](tutorial.md#monitor).

## Let an agent handle setup

[Copy the setup request](../INSTALL.md) into the project’s regular chat. For project setup with `--client`, `--json` returns a machine-readable report. `--check` compares the selected files to this Factory version without writing. Use the same client and selection as the install.

```sh
python3 -IB skills.py ../orders --client codex --goal-only --check --json
```

A successful check means the files match. Reopen the target project to check that the client sees the command. [Interpret the status and exit code](../INSTALL.md#how-to-interpret-a-result).

## What gets copied

Run the installer from a trusted Factory checkout. First omit `--install` to see the file list. Replace `../orders` with an existing application directory and keep it stable during setup.

One goal per session. [Install just the coordinator](day-one.md) using `--goal-only`. It adds a single instruction file in Claude Code or Kiro, two files in Codex and four with `--client all`. This also works alongside older planning skills. To install the coordinator and the three planning skills together, use `--with-goal` instead. Add `--with-build` as well for a separate chat-only proposal skill. Neither option starts a session.

| Option | Claude Code | Codex | Kiro | All |
|---|---:|---:|---:|---:|
| `--goal-only` | 1 | 2 | 1 | 4 |
| `--with-goal` | 7 | 8 | 5 | 20 |
| `--with-goal --with-build` | 9 | 10 | 6 | 25 |

Default planning install. Omit all three options for the original three standalone skills.

| Terminal command | Project files added |
|---|---|
| `python3 -IB skills.py ../orders --client claude --install` | Three `.claude/skills` folders and three agents in `.claude/agents` |
| `python3 -IB skills.py ../orders --client codex --install` | Three `.agents/skills` folders, each including an explicit-invocation policy |
| `python3 -IB skills.py ../orders --client kiro --install` | Three `.kiro/skills` folders and the optional `factory-guide` agent |
| `python3 -IB skills.py ../orders --client all --install` | All 16 files above |

Optional fourth skill. Include `--with-build` in both preview and install to add [project proposals](project-build.md). A fresh install then adds 8 files for Claude Code, 8 for Codex, 5 for Kiro or 21 for all clients. The installed builder proposes edits in chat only. It has no Factory run modes. Use the regular Kiro agent for this skill.

No project build or model call runs during setup. You can use the installed commands in a project without a Factory checkout afterward. No application runtime, test framework or AWS credential is required for the skills themselves.

- Repeat or update. Identical files show `SAME`. Compare a conflict with your local copy and merge deliberately. The installer never upgrades existing content. It checks the listed locations, not every plugin or user-level alias.
- Share or remove. Review the diff, keep the [MIT notice](../LICENSE) with redistributed copies and follow the project's own review process. To retire the skills, revert your installation commit or remove only the files you added. Leave unrelated settings and folders intact.
- If commands are missing. Reopen the trusted root where you installed them. Confirm the hidden folders are present, check the selected skill path and respect managed restrictions. A different branch or worktree needs the same reviewed files.

### Upgrade without losing local changes

An existing install keeps its old instructions. If a preview reports a conflict, compare against a clean installation in a temporary folder. From the trusted Factory checkout, use the same client and selection as your application. This example includes the coordinator and the three planning skills for Claude Code.

```sh
preview=$(mktemp -d) &&
python3 -IB skills.py "$preview" --client claude --with-goal --install &&
printf 'New files to compare in %s\n' "$preview"
```

Compare the generated files with their counterparts in your project using your editor. For Claude Code, check the agent as well as the skill. Preserve local customizations. Review and merge each change through your normal process. When the files match, the regular installer can add any missing ones. Intentionally customized files will continue to show a conflict. Keep managing those manually.

## Control the input

The goal coordinator can inspect the trusted project, share relevant context with subagents and make local changes for explicit implementation requests. Use a scoped workspace, review host access and keep secrets, private records and reserved tests outside it. Prompts cannot enforce isolation. Subagent calls can cost money.

For standalone `factory-research` the question-only path asks for no tools. For more evidence, select one to three small UTF-8 text files that your organization allows this model to read. Check the whole path for links and the content for credentials, customer data, raw logs or withheld tests. Your client can include previous messages, project instructions and other context. Start fresh in an approved workspace. Skill instructions are guidance, not a sandbox.

Optional local check from the Factory folder, using the bundled example

```sh
python3 -IB skills.py . --scope examples/java-sqs/RetryLab.java examples/java-sqs/template.yaml
```

It checks paths, regular files, the 24 KiB limit per file and text encoding. It prints a prompt suffix without the file contents. It cannot certify confidentiality. It rejects hidden paths, links, some sensitive names and complex filenames. Use a reviewed excerpt for large files or unusual paths. Keep the question on one line after ` -- `.

## Change the evidence for your stack

| Project | Choose together | What to ask |
|---|---|---|
| Java with Maven or Gradle | Handler and a matching test or build file | Does the existing test cover a second delivery? |
| AWS Lambda and SQS | Handler and relevant SAM or CDK source | Will the queue integration honor a per-message failure? |
| Go and TypeScript | Provider and client tests | Can an older client handle this response? |
| Another stack | One public interface and a test | Which behavior could a seemingly faster change break? |

Use the project’s actual test runner separately. Skill selection neither executes the test nor observes a live environment. Compare [JUnit output](junit.md) if your runner produces it. The numerical [research program](experiments.md) is a separate tool for scheduling CI checks.

## Plan an experiment

For a routine fix, skip the budget. [`factory-research`](ai-research.md) normally compares the current approach with one alternative. When several designs are worth measuring, give either `factory-goal` or `factory-research` a budget of 2 to 40 distinct options. Choose one prompt.

Codex, including a coordinator-only install

```text
$factory-goal Plan how to finish CI sooner while running every check. Budget 10 options. Stop after 3 misses.
```

Claude Code or Kiro with the planning skills

```text
/factory-research Plan how to finish CI sooner while running every check. Budget 10 options. Stop after 3 misses.
```

Use `/factory-goal` in the main Claude Code or regular Kiro session if you installed only the coordinator. Use `$factory-research` for standalone research in Codex. The budget asks for a plan. It grants no additional tool calls, agents or test runs.

1. Agree on a baseline, metric, tie-break and required checks. Reserve fresh cases for the final test. In the example, the first four options explore different ideas. A proposal, a repeat timing or a retry adds no measured alternative.
2. Keep the best option that passes the checks, even if it came first. After four, count a miss each time a distinct measured option fails to beat that leader. If trial four leads and five through seven miss, stop at seven. A new leader at seven resets the count. If nothing qualifies, use the budget and keep the baseline.
3. Record the stop reason, trial count and retained option. Check that option on fresh cases once. A failed check rules it out. Missing evidence leaves the outcome inconclusive.

For noisy outcomes, one check can use a whole batch. Fix a gain target, a loss limit and the number of fresh independent pairs before testing. Log the cost, score and worst case for each option. A losing attempt can end when too few pairs remain to succeed. Never declare success partway through. The skill only plans the test. Run the [optional comparison tool](confirmation.md) separately in the Factory checkout.

Omit the stop sentence to plan for all ten. Replace it with `Stop on first record.` to stop at the first qualifying improvement after four. Choose one rule in advance. [Record results from any stack](iterations.md#record-your-own-results) or [run the scheduling demo](iterations.md#try-adaptive-stopping-with-recall).

## One light check before a shared pilot

A team can record this in the existing ticket. Pick one owner, permitted inputs, a spending limit and a stop rule. For example, the orders team allows two synthetic files, one research question and ten minutes of local checks. Stop on a missing or duplicate write. Host permissions and billing controls enforce access and spend. The prompt cannot enforce either.

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)
