# Develop in Claude Code

Use these project skills from the Claude Code terminal in a trusted checkout. **Your existing Claude Code login is sufficient for the interactive path.** No OpenAI key, plugin installation, GitHub access or second model process is needed. Normal Claude usage limits and charges still apply. Claude reads supplied context through its configured provider. Keep sensitive work in an approved private environment.

The five commands are local project instructions. They add no shell hooks, permission grants, scheduled jobs or external writes. You run verification separately. For a noninteractive factory invocation with an authorized Anthropic API account, see [Claude transport](claude-transport.md).

## First rehearsal

From the repository root on Linux or macOS, use Python 3.11+ and an installed, signed-in Claude Code CLI. Inspect the checkout before trusting it. In your terminal, run these commands with fresh output names.

```sh
python3 factory.py demo --out runs/hello-demo
python3 pipeline.py --demo --out reports/tour
claude
```

Inside Claude Code, run each command on its own line. The first two inspect files produced by the Python rehearsals. No Docker is required for this section.

```text
/factory-review runs/hello-demo
/factory-monitor reports/tour
/factory-design Greet a visitor with a blank name while preserving every nonblank name.
/factory-research Would changing CI job order reduce time to the first failure?
```

Expect a review that labels simulated judgments, a dated synthetic snapshot, an **unapproved** design and a proposal with a stopping rule. The research skill uses the bundled sources. The monitor reads one saved observation and stops. To inspect a parallel batch, use `/factory-monitor runs/batch-01` with the name of a folder produced by [parallel.py](parallel.md).

## Write a candidate and check it

Use a fresh Claude session if you previously opened withheld scenarios or unrelated material. The demo task uses the [synthetic design](../examples/design.json) and [greeter policy](../pilot.json). In a second terminal at the same root, reserve a **new** directory. Confirm `runs/` is trusted and free of symlinks. Stop if the ID already exists and choose a fresh ID instead.

```sh
mkdir -p runs
mkdir -m 700 runs/hello-01
```

Invoke the builder only after checking the project path, input files and reserved folder are free of links and both `candidate/` and `evidence/` are absent. Entering the command confirms these checks. The fresh agent cannot inspect symlink metadata or read earlier conversation turns.

```text
/factory-build demo hello-01
```

The only expected new file is `runs/hello-01/candidate/examples/greeter/src/greeter.py`. Check the proposed path if prompted and decline writes elsewhere. If a permission check blocks the agent, follow the team's usual review process without bypassing safeguards. Inspect the resulting source and check the baseline and tests remain unchanged. Never run generated code on the host.

Verification needs a working Docker engine and the reviewed image digest from `pilot.json` already present locally. See the [first lab](onboarding.md) for the one-time image pull. With the trusted harness, run the following in your terminal.

```sh
python3 factory.py check . runs/hello-01/candidate --out runs/hello-01/evidence
```

If the check fails, keep the failure for a person to inspect. Do not relax the evaluator. After success, request a separate review in Claude Code.

```text
/factory-review runs/hello-01/evidence
```

The trusted baseline should pass regression and fail the new acceptance case for the expected reason. The proposed code should pass both. Only declared editable files from the candidate are covered. Local evidence cannot authorize a factory draft. An independent human reviews the full change and the user journey.

## Use more than one Claude terminal

Preview the [Git worktree plan](worktrees.md) before opening [Herdr tabs](herdr.md). Reserve one editable worktree for each change. Check `git status --short --branch` in each tab before starting a Claude session. Each worktree contains the tracked skills from its starting commit. A different project's worktree may lack them. Keep these skills in a trusted factory checkout and follow the private baseline flow below for that case.

Use the Research tab for a bounded question and the Review tab to challenge a saved result. The three shared tabs start in the original checkout, so they do not see uncommitted files from other worktrees. For an evidence review, start a fresh session in the worktree containing the relevant relative `runs/` path. Use the Observe tab for `pipeline.py` and open separate browser tabs for the revisions you want to follow. Give each run a fresh ID. Keep high-risk work and all release decisions with the responsible people.

## Use a private project

1. Work in a dedicated private checkout with only approved inputs. Reserve `runs/task-01/` and place an unchanged baseline with the policy's selected files under `runs/task-01/baseline/`. Preserve their project-relative paths. Check for symlinks and keep the candidate and evidence destinations absent.
2. Prepare `pilot.local.json` according to the [runbook](runbook.md). This interactive exercise accepts one existing `src` Python module and one deterministic function. Keep the reviewer-owned acceptance script outside the builder's selected context. For effective secrecy, use a separate verification environment with the withheld files mounted only there.
3. Start with `/factory-design` and a short sanitized goal. A human resolves missing fields, sets a distinct owner and reviewer, and confirms the rollback and examples. Record the independently approved contract as `design.local.json` in the root. The design's status is a declaration. It cannot authenticate a reviewer.
4. Invoke `/factory-build private task-01 reviewed` only after an independent human reviews the design, your organization approves these inputs for Claude and you verify the workspace is fresh and link-free. The final word records your confirmation in this invocation. The agent must stop if it is absent. Use a new ID for each attempt. If permissions are denied or context is insufficient, stop and review the scope with the owner.
5. Inspect the candidate, verify it in your terminal and give only the approved evidence folder to the reviewer. Keep private material out of the public repository.

```sh
python3 factory.py --policy pilot.local.json check runs/task-01/baseline runs/task-01/candidate --out runs/task-01/evidence
```

## Verify the project definitions

```sh
claude plugin validate .claude/skills --strict
claude plugin validate .claude/agents --strict
python3 -m unittest -v test_claude_skills
```

Both [strict checks](https://code.claude.com/docs/en/plugins/cli-reference#validate-a-directory) passed with Claude Code 2.1.346. The Python tests check discovery paths, command contracts, restrictions and local evidence handling with a stub verifier. Neither check proves model behavior. For a manual check, the synthetic rehearsal produced four exit codes in order (0, 1, 0, 0) and six example revisions. If commands are missing, start Claude Code from this checkout, confirm the hidden `.claude` directory was included in the download and inspect `/skills` and `/agents`. Respect any managed restrictions.

- All five slash commands are marked for manual invocation and each runs in a fresh subagent context. They receive the supplied text plus applicable project instructions, without prior chat history. Claude can also select named agents based on their descriptions in ordinary conversation.
- Three specialists have only Read. The dedicated candidate writer has Read and Write, subject to normal permissions. No specialist requests a shell, network tool or another agent. The instructions and path patterns guide model behavior. They do not enforce a filesystem sandbox or an exclusive file creation lock. Use a separate checkout for each writer.
- Keep prompts free of secrets, pasted logs, shell snippets, file mentions and customer data. Even a read-only agent can send the contents it sees to the configured model. A separate context does not make two model judgments independent human approvals.

Official Claude Code references cover [skill discovery and invocation](https://code.claude.com/docs/en/skills), [subagent tool restrictions](https://code.claude.com/docs/en/sub-agents), [project instructions](https://code.claude.com/docs/en/memory) and [permissions](https://code.claude.com/docs/en/permissions).
