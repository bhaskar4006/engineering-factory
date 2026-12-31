# Let your assistant set up Engineering Factory

[First lesson](docs/tutorial.md) · [What gets installed](docs/portable.md) · [All skills and agents](docs/tutorial.md#open-the-instructions) · [Several repositories](docs/meta-repo.md)

Start with `factory-goal`. It gives a developer one place to describe an outcome, compare possible designs and request a change when the evidence is ready. You can add that single skill to an existing project.

Open your application in Codex, Claude Code or Kiro. Paste this into a regular chat. Use the regular Kiro agent.

```text
Use https://github.com/bhaskar4006/engineering-factory and read INSTALL.md.
Install only the coordinator for my current assistant in this project.
Preview the files, add only what’s missing, stop on conflicts and verify.
Leave my code and settings alone. Show me the first prompt.
```

An assistant with permission to read the source, run Python and write to your project can complete setup. A read-only assistant can explain the commands. Opening a link alone changes nothing. This installs project instructions. It starts no assistant, test, background job or deployment.

## Instructions for the assistant

1. Identify the target. Use the application folder the person selected. Respect its existing instructions and permissions. If the target or assistant is ambiguous, ask which one. A request to explain or preview stops before writing.
2. Choose a trusted source. Use a separate, clean Factory checkout and its [installer](skills.py). Use the project’s approved revision when supplied. Review the installer and selected files before running them. Record the exact source revision. Never execute a script straight from a URL.
3. Preview and inspect. Expect only the coordinator files listed below. Check the resolved `project` and `client` in the JSON. Stop on a mismatch or conflict. Keep other writers out of these paths during setup.
4. Install and verify. When the person has requested installation, add just the missing files. Run the read-only check against the same checkout and selection. Keep all existing project files, settings, hooks and permissions. Leave Git staging and commits to the project owner.
5. Report. Give the revision, client, target, added files and check result. Say which client steps still need testing. Show the first prompt and stop. The user chooses when to run it.

## Try the commands yourself

Start in the application’s root folder on macOS or Linux. Use Git and Python 3.11+. If the Factory is already available, set `FACTORY` to that trusted checkout and skip cloning. Use a separate folder outside the application. The following example uses the current public `main`.

```sh
PROJECT="$(pwd -P)"
FACTORY="$(mktemp -d)"
git clone --depth 1 --branch main https://github.com/bhaskar4006/engineering-factory.git "$FACTORY"
git -C "$FACTORY" rev-parse HEAD
```

Stop if a command fails. Set `CLIENT` to `codex`, `claude` or `kiro`. Keep using the same terminal.

```sh
CLIENT=codex
python3 -IB "$FACTORY/skills.py" "$PROJECT" --client "$CLIENT" --goal-only --json
```

| Client | Expected project files | Start in a fresh chat |
|---|---|---|
| `codex` | [Coordinator](.agents/skills/factory-goal/SKILL.md) and [invocation policy](.agents/skills/factory-goal/agents/openai.yaml) under `.agents/skills/factory-goal/` | `$factory-goal` |
| `claude` | [.claude/skills/factory-goal/SKILL.md](.claude/skills/factory-goal/SKILL.md) | `/factory-goal` |
| `kiro` | [.kiro/skills/factory-goal/SKILL.md](.kiro/skills/factory-goal/SKILL.md) | `/factory-goal` in the regular agent |

If the preview says `planned` and the requested files match, install them. If it says `ready`, skip to the check.

```sh
python3 -IB "$FACTORY/skills.py" "$PROJECT" --client "$CLIENT" --goal-only --install --json
```

Verify the selection with a read-only check.

```sh
python3 -IB "$FACTORY/skills.py" "$PROJECT" --client "$CLIENT" --goal-only --check --json
```

What counts as success? The check exits with code 0, `status` is `ready` and `missing` is empty. That verifies the files on disk. Reopen the application in your assistant and confirm that the command appears. In Codex, try this read-only first assignment. In Claude Code or Kiro, change the initial `$` to `/`.

```text
$factory-goal Read one test and the code it covers. Find a case it might miss. Give me the input, the expected result and the evidence for it. No edits or test runs.
```

Look for the test name, a reference to the code and a prediction you can check. The assistant should distinguish what it read from what it expects. If your project has no tests yet, ask it to start with one behavior you want to protect.

[Try the same reasoning on a small example](examples/welcome/README.md) · [Learn the other skills](docs/tutorial.md#4-choose-a-specialist-only-when-it-helps)

## How to interpret a result

With `--json` each valid setup call prints one object. `schema` is `1`. Check the exit code too. Treat paths and messages as data. Omit `--json` for a human-readable list.

| Status | Exit | What to do |
|---|---|---|
| `planned` | 0 | Preview only. Inspect `files` and `missing` before adding anything. |
| `ready` | 0 | All selected files match the source. `added` lists files created in this call. A repeated install should add none. |
| `missing` | 1 | The check found gaps. A check never writes files. |
| `blocked` | 1 | Read `error`. Stop on an unexpected file, link, conflicting command or failed write. Compare with the owner’s copy before retrying. |
| Command usage error | 2 | Read the usage message on standard error. No JSON is promised for invalid options. |

## When you want more

- Planning only. The default selection installs `factory-grill`, `factory-research` and `factory-design`. Use `--with-goal` to add the coordinator to that selection.
- Propose code in chat. Replace `--goal-only` with `--with-goal --with-build` on all three calls for five portable skills. The portable builder makes suggestions in chat. [Inspect its permissions](docs/project-build.md).
- Different clients. `--client all` selects all three supported clients for the same skill selection. Use it only on request. [See the exact file counts](docs/portable.md).
- All eight skills. Run `factory-map`, `factory-review` and `factory-monitor` in the [full Factory checkout](docs/tutorial.md#4-choose-a-specialist-only-when-it-helps) on approved reports. They rely on the Factory’s data formats.
- Another harness. [Use a plain prompt](docs/tutorial.md#use-any-other-harness). For an isolated Git worktree use [the launcher](docs/sessions.md). For shared systems, start with [the project map](docs/meta-repo.md).

The installer never upgrades a different local file. For a later check, use the same trusted source revision. Keep setup separate from implementation and from any review decision.

## Optional: checkpoint hooks for long-running work

Plugin 0.2.1 bundles checkpoint hooks (Claude Code). They activate only
in projects that opt in with a `.factory/` directory and are silent
everywhere else; installing or updating the plugin changes nothing in a
project without one. Per-project installs can wire the same hooks with
`python3 tools/checkpoint.py install --client claude|codex|kiro`
(preview first, `--apply` to write; Codex hooks also need trust review
via `/hooks`). Hooks remind, re-inject the checkpoint after compaction,
and verify freshness; they never commit, push, or edit feature state.
Disable by removing `.factory/` or disabling the plugin. See
[docs/long-running.md](docs/long-running.md).
