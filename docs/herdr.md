# Set up Herdr

[Documentation index](README.md) · [Continue the first lesson](tutorial.md#2-give-the-coordinator-one-goal) · [Try two projects in parallel](parallel-work.md)

A tab named “retry safely” is easier to return to than one named after a process. Herdr is the preferred terminal for keeping independent projects visible in separate tabs. The coding assistant inside each project runs the agents. Your usual terminal works too.

## Start one session

1. On Linux or macOS, use `brew install herdr` if you already use Homebrew. Otherwise choose the [official release for your system and CPU](https://github.com/herdrdev/herdr/releases) and follow the [installation guide](https://github.com/herdrdev/herdr/blob/fc0f99a5c54e40e60270c4f91c20ebaef03bb924/docs/next/website/src/content/docs/install.mdx).
2. In your regular terminal, run the commands below. The second one starts or reattaches to a local session called `factory`.
3. Inside Herdr, run `pwd`. Change into the project you meant to open. In a Git repository, check `git status --short --branch` before editing.

```sh
herdr --version
herdr --session factory
```

Try one tab first. Open [the checkout lesson](tutorial.md#2-give-the-coordinator-one-goal). When you have another project, press Ctrl+B, release, then press lowercase c to open a new tab. Use the same prefix with n or p to switch tabs, ? for help or q to detach. Reconnect with `herdr --session factory`. Detaching leaves the session running. Rebooting the machine can stop the work. [Default shortcuts](https://github.com/herdrdev/herdr/blob/fc0f99a5c54e40e60270c4f91c20ebaef03bb924/docs/next/website/src/content/docs/keyboard.mdx)

## Optional layout for a team

The example below creates several task tabs for people who want a dedicated place for each activity. You can skip it in the first lesson. Run the helper from a second terminal in the Factory checkout with a local `main` branch. The helper needs a full Git clone for the worktree example.

Use a [Herdr](https://github.com/herdrdev/herdr) workspace to keep independent work visible in one terminal window. Each build tab opens its own [Git worktree](worktrees.md). Three shared tabs start in the original checkout. The example has five tabs.

| Tab | Starting directory | Use it to |
| --- | --- | --- |
| Research | Original checkout | Compare alternatives, choose a test and agree on the expected behavior. |
| Build csv-export | `../engineering-factory.worktrees/csv-export` | Work on the export and its column-order check. |
| Build cost-rounding | `../engineering-factory.worktrees/cost-rounding` | Test fractional costs independently. |
| Review | Original checkout | Compare each worktree with the approved base, check scope and challenge the proposed fix. |
| Observe | Original checkout | Inspect the [pipeline report](pipeline.md) for the exact revision and target environment. |

A task with no declared writes is labeled Inspect. Labels express intent. Every shell has the permissions of its local user. The three shared tabs see the same files. Reserve edits for the assigned worktree and separate ports, caches and test data.

## 1. Preview with or without Herdr

Run in the factory checkout with Python 3.11 or newer and Git. Use a trusted repository. If you already have a report, run only the preview command.

```sh
mkdir -p reports
python3 tools/worktrees.py plan examples/worktrees.json --repo . > reports/worktrees.json
python3 tools/herdr.py preview reports/worktrees.json
```

Preview reads the report and rechecks Git locally. It opens no shells and does not require Herdr. Add `--json` for a machine-readable layout. The preview lists the session, tab labels, directories, task branches, live worktree states and Tab approval.

An ordinary terminal works too. After creating the approved worktrees, open a new tab for each role, set its title, and use the corresponding quoted `cd --` line from the preview. Check `git status --short --branch` before editing. The helper never types these lines into your terminals.

## 2. Create the reviewed worktrees

If any task is pending, follow [the worktree creation steps](worktrees.md#2-create-the-local-branches-and-files). Refresh the report and preview.

```sh
python3 tools/worktrees.py status examples/worktrees.json --repo . > reports/worktrees.json
python3 tools/herdr.py preview reports/worktrees.json
```

All task worktrees must be ready when opening. A changed path, wrong branch, different starting commit or dirty worktree stops the operation. Keep existing work and inspect it before deciding how to proceed. The worktree approval covers the Git plan. The separate tab approval also binds the local session and tab layout. These digests detect changed inputs. They do not authenticate a person.

## 3. Open only when you choose

Use an installed [Herdr release](https://github.com/herdrdev/herdr/releases). In a separate terminal, start or attach to a trusted local session with an ordinary interactive shell.

```sh
herdr --version
herdr --session factory
```

Back in the factory checkout, replace the placeholder with the reviewed Tab approval from step 2.

```sh
python3 tools/herdr.py open reports/worktrees.json --approve 'REVIEWED_TAB_SHA256'
```

Select the new Factory workspace in Herdr. The helper requests no focus change and verifies tab labels, workspace membership and each pane's directory. Running the same command immediately again reuses a matching workspace. For another named session, use the same `--session` value on preview, open and the Herdr launcher. A different session produces a different approval digest.

The helper talks to the already-running local session. It never starts a server, contacts a remote machine, launches an agent or watcher, submits terminal input, schedules work or closes a pane. Herdr itself creates normal shell processes. Check your shell startup scripts, plugins and session restore settings first. For offline work, review Herdr's own background update and saved machine settings. This helper does not change them.

Keep the session when you leave. With default shortcuts, press Ctrl+B then lowercase q to detach. Reattach with `herdr --session factory`. Once editing starts, reattach directly instead of asking the helper to open dirty worktrees again.

## If opening stops

- No CLI or server. Use the manual tabs above or check your PATH and the named local session. The executable must resolve to an absolute path.
- Different or partial layout. Inspect the workspace in Herdr. The helper leaves existing shells intact, including any tabs created before an error. Keep useful work, finish the layout manually, or preview a distinct session.
- Directory mismatch. Check whether shell startup changed directories or an existing pane moved. Confirm the worktree branch before editing.

## Interface and verification

The helper uses the [Herdr CLI](https://github.com/herdrdev/herdr/blob/v0.9.5/docs/next/website/src/content/docs/cli-reference.mdx) over its [local socket API](https://github.com/herdrdev/herdr/blob/v0.9.5/docs/next/website/src/content/docs/socket-api.mdx). It lists and creates workspaces, renames the initial tab, creates the remaining tabs, then lists tabs and pane metadata. It never reads terminal contents.

[Herdr Core](https://github.com/herdrdev/herdr-core) is a separate headless terminal runtime. Its [`hc` commands](https://github.com/herdrdev/herdr-core/blob/master/docs/commands.md) manage terminal processes and attachments. This integration uses the visual workspace and tab commands in `herdr`. It requires no `hc` installation.

Verified with [Herdr v0.9.5 for Linux x86-64](https://github.com/herdrdev/herdr/releases/tag/v0.9.5) in a disposable local session. Two synthetic Git worktrees produced five distinct tabs. A second open reused the workspace. Run `python3 -m unittest -v tests.test_herdr` for offline tests with temporary Git repositories and a simulated Herdr CLI.
