# Develop in Claude Code

Use these project skills from the Claude Code terminal in a trusted checkout. **Your existing Claude Code login is sufficient for the interactive path.** No OpenAI key, plugin installation, GitHub access or second model process is needed. Normal Claude usage limits and charges still apply. Claude reads supplied context through its configured provider. Keep sensitive work in an approved private environment.

The seven commands are local project instructions. They add no shell hooks, permission grants, scheduled jobs or external writes. You run verification separately. For a noninteractive factory invocation with an authorized Anthropic API account, see [Claude transport](claude-transport.md).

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

## Settle requirements before asking for code

Use `/factory-grill` before `/factory-design` on a new or disputed change. It uses only your sanitized goal. Each invocation is a fresh fork with no prior conversation. One round ends with a recommendation, its tradeoff, a counterexample and a short **Carry forward** line. Give it your own answer explicitly in the next round.

```text
/factory-grill Show Guest for visitors without a name.
```

A useful first question is whether an all-space name counts as absent and whether padding is meaningful on nonblank names. The recommended answer might detect blankness with a trim while preserving the original string for display. Trimming all names looks simpler but would change existing output. A recommendation is a proposal until you choose it.

```text
/factory-grill Goal is a safe fallback. Decision from the product owner is Guest for empty or whitespace-only strings. Preserve named visitors including padding. Remaining question is compatibility with receipt exports. No data migration.
```

Have the owner verify consumer expectations. Unknown compatibility and irreversible effects block progress. Return the evidence in a fresh round, then give the resolved goal and constraints to `/factory-design`. Keep the final decision with a person. No skill carries context, approvals or private files into the next one.

## Map only the selected package

In your terminal, create a synthetic packet in a fresh report folder.

```sh
python3 spec.py demo --out reports/ticket
```

Inspect `reports/ticket/context.json` yourself. Confirm it is small, authorized for the configured provider, link-free along its whole path and matches the intended scope. Review the revision, design and package boundary. Use the map command in Claude Code only after approving this one file for that purpose.

```text
/factory-map reports/ticket
```

Expect the selected package, upstream dependencies, downstream consumers and the checks needed by each role. A path in the report identifies a reference. The agent cannot establish source behavior or ownership from it. Stop if a relationship, revision or compatibility claim is missing or disputed. Check the catalog independently. The fork reads only the packet and cannot inspect symlink metadata or follow references.

For real work, substitute trusted paths for FILE, DESIGN and CATALOG and choose a fresh output name. Run this outside Claude Code in an authorized private workspace.

```sh
python3 spec.py check FILE --design DESIGN --catalog CATALOG --out reports/ticket
```

Inspect and authorize the new context packet before invoking the skill. The operator must make sure the ticket directory name starts with a lowercase letter and uses at most 40 lowercase letters, digits or hyphens. The map command accepts one directory only. Granting access to a packet never approves a build.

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
python3 factory.py check . runs/hello-01/candidate --design examples/design.json --out runs/hello-01/evidence
```

The design flag adds two Docker runs to check the visible examples on both revisions. It records which examples pass on each. Omit the flag for the four basic checks when you already know a peer will review the change.

If the check fails, keep the failure for a person to inspect. Do not relax the evaluator. If you want an independent critique of the saved evidence, you can explicitly request it in a fresh Claude Code context.

```text
/factory-review runs/hello-01/evidence
```

The trusted baseline should pass regression and fail the new acceptance case for the expected reason. The proposed code should pass both. Only declared editable files from the candidate are covered. Local evidence cannot authorize a factory draft. A person follows the trusted review policy and checks the full change and the user journey.

### Read the review as evidence

Only a person can request `/factory-review`. It is optional. Never call it automatically, through hooks, from the builder or from another skill. The command critiques an existing evidence file and diff in a fresh context. It cannot determine eligibility, perform a human review or approve anything.

The reviewer uses only the saved diff and evidence file. Expect checks on design, alternatives, time and space complexity, latency tails, parallelism and ordering, retries and failure recovery, security, maintainability, local tests and integrated tests. Each row needs evidence or a justified N/A. For the greeter, there is a plausible reason to mark retry policy inapplicable to a pure function. Missing integrated test evidence remains an open question. A fast local check cannot establish a production p99.

The reviewer stops at the evidence report. A person can rehearse risk routing with `python3 review.py demo` and follow the [review guide](review.md). For narrowly scoped low-risk work, `AUTHOR_ELIGIBLE` means the author can make a human decision under the trusted policy. `PEER_REVIEW` requires an independent person. `BLOCK` means stop and investigate. Keep any decision separate from the conversation. A model opinion cannot override review policy, CI or ownership rules.

**Manual retrospective.** At your chosen interval, compare a completed change, an intervention and a missed defect. Record one check to improve, who owns it and when to try it. Use only approved, minimized evidence. These skills never schedule a retrospective or start a self-review agent.

## Use more than one Claude terminal

Preview the [Git worktree plan](worktrees.md) before opening [Herdr tabs](herdr.md). Reserve one editable worktree for each change. Check `git status --short --branch` in each tab before starting a Claude session. Each worktree contains the tracked skills from its starting commit. A different project's worktree may lack them. Keep these skills in a trusted factory checkout and follow the private baseline flow below for that case.

Use the Research tab for a bounded question. A human can open the Review tab to challenge a saved result on demand. The three shared tabs start in the original checkout, so they do not see uncommitted files from other worktrees. For an evidence review, start a fresh session in the worktree containing the relevant relative `runs/` path. Use the Observe tab for `pipeline.py` and open separate browser tabs for the revisions you want to follow. Give each run a fresh ID. Keep high-risk work and all release decisions with the responsible people.

## Use a private project

1. Work in a dedicated private checkout with only approved inputs. Reserve `runs/task-01/` and place an unchanged baseline with the policy's selected files under `runs/task-01/baseline/`. Preserve their project-relative paths. Check for symlinks and keep the candidate and evidence destinations absent.
2. Prepare `pilot.local.json` according to the [runbook](runbook.md). This interactive exercise accepts one existing `src` Python module and one deterministic function. Keep the reviewer-owned acceptance script outside the builder's selected context. For effective secrecy, use a separate verification environment with the withheld files mounted only there.
3. Resolve scope with `/factory-grill`. Give the settled constraints to `/factory-design`. A human resolves missing fields, sets a distinct owner and reviewer, and confirms the rollback and examples. Record the independently approved contract as `design.local.json` in the root. Check the scoped packet and use `/factory-map` before handing off. The design's status is a declaration. It cannot authenticate a reviewer.
4. Invoke `/factory-build private task-01 reviewed` only after an independent human reviews the design, your organization approves these inputs for Claude and you verify the workspace is fresh and link-free. The final word records your confirmation in this invocation. The agent must stop if it is absent. Use a new ID for each attempt. If permissions are denied or context is insufficient, stop and review the scope with the owner.
5. Inspect the candidate, verify it in your terminal and give only the approved evidence folder to the reviewer. Keep private material out of the public repository.

```sh
python3 factory.py --policy pilot.local.json check runs/task-01/baseline runs/task-01/candidate --design design.local.json --out runs/task-01/evidence
```

## Verify the project definitions

```sh
claude plugin validate .claude/skills --strict
claude plugin validate .claude/agents --strict
python3 -m unittest -v test_claude_skills
```

Use both [strict checks](https://code.claude.com/docs/en/plugins/cli-reference#validate-a-directory) with the installed Claude CLI. The Python tests check discovery paths, command contracts, restrictions and local evidence handling with a stub verifier. Neither check proves model behavior. For a manual check, the synthetic rehearsal produced four exit codes in order (0, 1, 0, 0) and six example revisions. If commands are missing, start Claude Code from this checkout, confirm the hidden `.claude` directory was included in the download and inspect `/skills` and `/agents`. Respect any managed restrictions.

- All seven slash commands are marked for manual invocation and each runs in a fresh subagent context. They receive the supplied text plus applicable project instructions, without prior chat history. Claude Code can select named agents outside slash commands. The reviewer instructions require a direct human request and reject automation. The operator remains responsible for enforcing this boundary.
- Five of the six specialists have only Read. The requirements coach uses no tools. The dedicated candidate writer has Read and Write, subject to normal permissions. No specialist requests a shell, network tool or another agent. The instructions and path patterns guide model behavior. They do not enforce a filesystem sandbox or an exclusive file creation lock. Use a separate checkout for each writer.
- Keep prompts free of secrets, pasted logs, shell snippets, file mentions and customer data. Even a read-only agent can send the contents it sees to the configured model. A separate context does not make two model judgments independent human approvals.

Official Claude Code references cover [skill discovery and invocation](https://code.claude.com/docs/en/skills), [subagent tool restrictions](https://code.claude.com/docs/en/sub-agents), [project instructions](https://code.claude.com/docs/en/memory) and [permissions](https://code.claude.com/docs/en/permissions).

## Design for another language

Use `/factory-design` to draft the smallest behavior change. For a route, UI or non-Python symbol, follow the [human handoff](spec.md#a-human-handoff-in-any-language) and your normal project tests. After inspecting the synthetic exercise, you can ask `/factory-map reports/welcome` about the direct caller. The entrypoint is a description. The writer must decline a human handoff.
