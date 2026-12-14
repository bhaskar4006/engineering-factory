# One worktree, one project, one conversation

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)

One conversation can hold the intent, competing designs and test results for a change. Give the next project a fresh conversation so a decision from the first project stays where it belongs.

A Git worktree gives the project a separate working folder and branch backed by the same repository. A session is the conversation in that folder. Where the client supports parallel agents, the two research assignments happen inside that session.

## Open a project

Use a trusted, fully cloned local repository on Linux or macOS with Python 3.11+ and a recent Git. If needed, download the toolkit first.

```sh
git clone https://github.com/bhaskar4006/engineering-factory.git
cd engineering-factory
```

[Start with a practice project](tutorial.md) if you want to learn the commands before using a live checkout.

Replace `../shop` with your checkout. Choose one client you already have installed and signed in.

| Tool | Run from the Engineering Factory folder | Send with your goal |
|---|---|---|
| Codex | `python3 -IB session.py ../shop --client codex --open` | `$factory-goal` |
| Claude Code | `python3 -IB session.py ../shop --client claude --open` | `/factory-goal` |
| Kiro CLI V3 | `python3 -IB session.py ../shop --client kiro --open` | `/factory-goal` in the regular agent |
| IDE | `python3 -IB session.py ../shop --client kiro --prepare` | Open the printed folder and use the Kiro command. |

Omit `--open` to preview the local branch, commit and path. The launcher checks the pinned commit for conflicting setup files before it reserves the project. A different skill, an extra file inside the selected skill or an existing Claude command with the same name can stop the preview. `--prepare` creates the worktree without starting a client. `--open` creates it and starts one interactive client. The launcher's Git steps stay local. The client uses your existing permissions, billing and model settings.

Send one message. In the new Codex chat, for example, enter

```text
$factory-goal Fix checkout. A valid $5 coupon takes a $30 order to $25. Retrying it leaves the total at $25. Keep other coupons working. Add and run local tests.
```

The coordinator chooses research, planning, implementation or assessment of a saved report. Where supported, it dispatches two read-only subagents and checks both findings. For a critical rule, it can use the [optional model checker](contracts.md) during authorized implementation. Routine changes skip that step. Look for an explicit report of which workers ran or why delegation fell back to one conversation.

## Open another project while the first runs

Leave the shop client open. In a new terminal at the Factory folder, point the same command at a different repository. You can use the same client twice.

```sh
python3 -IB session.py ../shipping --client claude --open
```

```text
/factory-goal Investigate whether a failed delivery could be lost on retry. Propose a test. No edits.
```

Return to the first project for its diff and test results. The second should have findings and no application changes. An approval prompt may pause either session. Closing the client can stop its work. No server, permanent background agent or scheduled hook is installed.

Optional direct start. In Codex or Claude Code, append `--goal 'Investigate slow receipt generation. No edits.'` to `--open`. The launcher prefixes the skill and passes one literal argument to the client. This can immediately send text to a model and incur charges. Command arguments can appear in shell history and process lists. For sensitive work, keep sensitive data out of the prompt and enter the goal in the approved chat. Kiro takes goals in chat.

## Two tasks in the same repository

Use the [scoped worktree workflow](worktrees.md) for this case. Decide the file boundaries before opening the sessions. The one-project launcher above reserves the whole checkout. Start a scoped plan before reserving the whole project.

Try the [two-task example](../examples/multitask.json) in a trusted Factory clone with a local `main` branch.

```sh
python3 -IB tools/worktrees.py plan examples/multitask.json --repo .
```

Read the two task descriptions and the proposed folders. One task owns the edit. The other investigates read-only. Both can read the same requirements. If the plan is correct, use the printed `approval` value with `tools/worktrees.py create` as shown in the [creation steps](worktrees.md#2-create-the-local-branches-and-files). Open each printed path in its own assistant session and include the task's file limits in the goal. These are coordination agreements. Check each diff before combining the work.

If the tasks depend on the same unresolved decision, agree on it first. When someone works in another clone, [compare their plan](worktrees.md#compare-plans-across-clones) and check the remote branch again before merging.

## What changes on disk?

- `../shop.worktrees/project` starts from the current local branch's committed tip. The original folder and its unfinished changes stay in place. Choose `--base main` to pin a different local branch or `--name receipts` for a different name. A base must be a valid local Git branch of up to 160 ASCII letters, digits or `._+/-` characters, starting with a letter or digit. The new branch is `factory/project` by default.
- The worktree receives only the selected coordinator definition, its Codex policy when applicable, and `.factory-tools/contract.py`. Existing identical files can be reused. Different files or unsafe paths stop setup. Inspect `git status` and stage product paths explicitly. Keep local tools out of product commits unless the team wants them.
- One broad session reserves the project against other Factory worktree plans in the same Git repository. Independent work in one repository needs [declared file scopes](worktrees.md) instead. Other clones and ordinary Git worktrees need human coordination. Shared Git configuration, hooks and external resources remain shared.
- To resume, open the existing worktree in the client. The launcher never replaces a branch or deletes a folder. If setup stops, run `git worktree list` in the original checkout and inspect the branch and local files. Follow your normal Git cleanup process after retaining the changes you need.

[Practice with disposable files](parallel-work.md) · [Client setup in an existing folder](day-one.md) · [Track a release separately](pipeline.md)
