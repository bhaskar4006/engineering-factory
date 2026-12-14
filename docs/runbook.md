# Operate a private pilot

A useful pilot lets a team watch one idea become a tested change and see where a person still needs to step in. Choose an engineer, a different reviewer and a release owner. Keep one issue active and make the first exercise synthetic.

Keep production credentials, personal data, access-control changes, infrastructure, schema migrations, payment logic and irreversible operations outside this pilot.

For ordinary work start with a [local Docker check](onboarding.md#3-bring-your-own-patch). Use your existing tools, [Codex](codex.md), [Claude Code](claude-code.md) or [Kiro](kiro.md). In Kiro, inspect the proposal in chat and save it separately. The commands below are a separate, supervised experiment with explicit provider access. A live build asks a builder for a patch and two fresh reviewers for critiques. These invocations can incur charges. No skill or hook starts them. For provider-driven builds, choose the model for each role before planning. This runbook describes the default OpenAI configuration. The optional [Claude Code API route](claude-transport.md) sends the selected context to Anthropic and uses a separate provider key, limits and accounting. Each CLI invocation can make multiple provider requests.

## Before any live run

- Use a trusted checkout of this harness on Linux or macOS, Python 3.11+, GitHub CLI and Docker. Review [pilot.json](../pilot.json). The runner invokes Python in a Linux container. Use a dedicated disposable host for untrusted code. Do not give the candidate access to a Docker socket or a credential-bearing self-hosted runner.
- The target is an existing private GitHub.com repository with a real base branch. For a synthetic exercise use a new private repository containing the two example files at their original paths. A public fork is unsuitable. The harness runs outside that repository.
- Use approved identities with the least privilege for each stage. Planning and building need repository metadata, issues and contents read access. Issue publication needs issues write. Draft creation needs contents and pull requests write. Never grant administration, Actions secrets or deployment privileges. Review repository hooks and CI before creating branches. A push can trigger a workflow even when the PR is a draft.
- Configure protected branches or rulesets for the target. Require fresh independent human review and full CI on the latest revision. Deny bypass and direct pushes to the base. This CLI does not enforce server settings.
- Data boundary. `plan` prints the issue and source locally. `build` sends issue body and approved file contents to OpenAI's [Responses API](https://developers.openai.com/api/reference/resources/responses/methods/create). Reviews also receive the diff. Use only if approved for that data. The requests set `store: false`, which does not guarantee zero retention. The separate probe is withheld from the requests. Inspect the data before approval. Use `check` instead if provider access is unsuitable.
- Set `OPENAI_API_KEY` only for build through your approved secret manager. No key is bundled. The pilot makes at most three serial requests per build attempt, up to 8,000 output tokens each, with no model retry. Set project spend limits and review price and model availability before use. Every rerun may cost money. Use distinct approved model choices when possible. The defaults use separate contexts on the same model.

Both providers' proposals and reviews are checked locally against the requested fields, types and allowed paths. The Responses API route requires a single completed assistant answer. A refusal alongside an approval, an incomplete message or repeated JSON fields stop the run. Inspect the input and reconcile usage before deciding to retry. A provider may bill for a rejected response.

## First live exercise

From the public harness root, set `TARGET` to your approved private sandbox. These optional commands seed a new empty repository only. They copy just the two synthetic files, without this repository's history.

```sh
TARGET=OWNER/PRIVATE-REPO
gh auth status
gh repo view "$TARGET" --json nameWithOwner,visibility
```

Verify the exact destination, PRIVATE visibility and an empty repository first. Skip this block for an existing project.

```sh
seed=$(mktemp -d)
mkdir -p "$seed/examples"
cp -R examples/greeter "$seed/examples/"
git -C "$seed" init -b main
git -C "$seed" add examples/greeter/src/greeter.py examples/greeter/tests/test_greeter.py
git -C "$seed" commit -m "Seed isolated greeting exercise"
git -C "$seed" push "https://github.com/$TARGET.git" main:refs/heads/main
```

Prepare local policy. Keep the policy beside the checks directory so its relative holdout path resolves. The pinned image must already be present when running tests. Review a new digest before replacing a pin.

```sh
python3 - "$TARGET" <<'PY'
import json, sys
with open("pilot.json") as source:
    config = json.load(source)
config["repo"] = sys.argv[1]
with open("pilot.local.json", "x") as dest:
    json.dump(config, dest, indent=2)
PY
docker pull "$(python3 -c 'import json; print(json.load(open("pilot.local.json"))["image"])')"
python3 factory.py demo --docker
python3 tools/release.py examples/release.json --repo "$TARGET" --limit 1 --json
```

### 1. Inspect the issue

The following command creates one issue. Run it only after checking the complete issue body, acceptance criteria and rollback in the preview. Verify the repository and permissions.

```sh
python3 tools/release.py examples/release.json --repo "$TARGET" --limit 1 --publish
```

Set `N` to the actual number returned by GitHub. Inspect the title, body, labels and URL. Stop on a mismatch. Check the project already has a readiness label. If missing, a maintainer can create it with `gh label create factory:ready --repo "$TARGET" --color 187861`.

```sh
N='REPLACE_WITH_ACTUAL_NUMBER'
gh issue view "$N" --repo "$TARGET" --json number,url,title,body,labels
```

### 2. Approve the scope

Only a reviewer who checked the exact issue, reversibility, acceptance and probe should apply the label. Run the plan separately from the build.

```sh
gh issue edit "$N" --repo "$TARGET" --add-label factory:ready
python3 factory.py --policy pilot.local.json plan "$N"
```

Read all displayed content, including the two configured model roles. A SHA-256 fingerprint identifies the reviewed inputs. It cannot verify a person's identity. Never automate approval. Use a trusted operator, policy, baseline tests and private evidence directory. For behavior shared across packages, stop here and use [the optional spec route](spec.md) to bind a design to the approved package map.

### 3. Authorize one provider-backed build and its two independent critiques

Skip this step for locally developed changes. It sends the scoped issue and code to the approved provider. Review the [cost limits](cost.md) first.

```sh
OUT="runs/issue-$N-attempt-1"
python3 factory.py --policy pilot.local.json build "$N" --approve 'PLAN_SHA256' --out "$OUT"
cat "$OUT/change.diff" "$OUT/evidence.json"
```

### 4. Decide whether to publish a draft

Stop to inspect the source, both review reasons and the checks. Remove provider credentials from this process. The next command needs no model key. It reruns the four checks, then creates a branch and a draft PR. It refuses to overwrite an existing branch.

```sh
python3 factory.py --policy pilot.local.json draft "$OUT" --approve 'EVIDENCE_SHA256'
```

Compare the PR head and base with the reported evidence and resulting commit. The local check and remote write are separate operations. Revalidate at merge time, especially after a rebase.

### If draft creation loses its connection

Stop before retrying. A request can succeed while its response is lost. The factory checks the branch name and commit returned by GitHub before it requests a draft. It then verifies the open draft, its number, both repositories, branches, revisions and the returned link. These checks use the responses already received.

An unconfirmed write reports the expected repository, branch and candidate SHA. Use the approved destination and issue number. The following commands only read GitHub.

```sh
ISSUE=1  # Replace with the approved issue number
BRANCH="factory/issue-$ISSUE"
gh api --hostname github.com --method GET "repos/$TARGET/git/ref/heads/$BRANCH" \
  --jq '{ref, commit: .object.sha}'
gh pr list --repo "github.com/$TARGET" --state all --head "$BRANCH" \
  --json number,state,isDraft,headRefOid,baseRefName,url
```

- Branch creation unconfirmed means this invocation made no PR request. A branch may already exist. If its commit differs, leave the branch untouched and consult its owner.
- Draft creation unconfirmed means GitHub confirmed the branch. Look for an existing PR before considering another write. Check the same-repository head, exact revision, base and current review state. A closed or merged PR also needs investigation.
- Missing or inaccessible results leave the outcome unknown. Check access, pagination, the GitHub page and any triggered CI before deciding how to recover. If the process died before reporting a commit, compare against the approved diff and base. Never infer identity from the branch name alone.

The tool performs no automatic retry, cleanup, deletion or force-push. If the right draft exists, resume [delivery tracking](#follow-the-draft-through-delivery). Otherwise follow the recovery table below with a maintainer.

## Adapt to a real project

1. In an approved private location, copy the policy and checks. Map one user journey to an existing small Python module. Choose the fewest context files. Use slash-separated paths from the repository root. The working directory must be a named subdirectory. The runner only receives listed files. It cannot download missing dependencies. Build a reviewed image with required dependencies and a Python entrypoint, then pin its digest.
2. The pilot accepts up to 40 UTF-8 regular, non-executable files, 24,000 bytes each and 60,000 encoded bytes of source context total. Edit up to five existing files inside a `src/` directory. End source files with newlines. Changes above 250 diff lines or 32,000 diff bytes must be split. No new files, binary edits, renames or deletes. Very large repositories with truncated Git trees stop.
3. Supply the regression command as an argument array and set `regression_pattern` to a positive test-count pattern for its runner. A trusted reviewer supplies a separate Python holdout injected as `_acceptance.py` under the configured working directory. The original must exit 1 with the expected failure marker. The candidate must exit 0 with the success marker. Both must pass regression. Do not accept unrelated failures or a command that discovers zero tests.
4. The commands run in fresh containers, no network or host mounts, non-root, read-only root, limited temporary storage, memory, CPU, processes and output. The program and test share a process or filesystem. A malicious program may misrepresent results. Use an external black-box verifier and isolated CI for stronger assurance.
5. The planner's declared paths must equal editable scope. For a manually created issue use the [template](../.github/ISSUE_TEMPLATE/factory.md) and one line of dependencies, either `None` or `#12, #14`. Each dependency must be closed as completed. Apply `blocked`, `status:blocked`, `factory:hold`, `security` or `high-risk` to stop subsequent plans. Labels are triage signals. The operator must still evaluate risk.

## Failure and recovery

| Symptom | Operator action |
|---|---|
| Test fails or reviewer objects | Inspect the local diff and error. Make a smaller issue or improve the test. Use a fresh attempt directory. Do not relax the test just to get a pass. |
| Base or issue changed | Review the change, regenerate the plan and rebuild. Approval never carries over. |
| Budget, transport or API failure | Stop and inspect the provider or GitHub before retrying. Check spend and whether an issue, branch or PR already exists. |
| Branch exists but no PR | Compare `factory/issue-N` to the recorded commit and current base. If verified, create a draft through GitHub on that branch. If uncertain, leave it for the owner. Never force-push. |
| Misbehavior in staging | Block release, record a reproducible synthetic case, revert through the service's reviewed process and verify the recovery signal. Reopen or file a new issue. |
| Stop all work | Stop the local command and remove the ready label. Check for an unfinished container or remote branch. Revoke the runner's access if needed. No persistent worker is installed. |

## Follow the draft through delivery

Use the printed PR number with the [delivery tracker](pipeline.md). For example, replace 42 with your draft number and confirm the actual environment name.

```sh
python3 tools/pipeline.py --repo "$TARGET" --pr 42 --target staging --out reports/pr-42-staging
```

Review the pull request head and release SHA separately. Verify the environment reports the correct release. Reopen review after a changed head. If the team promotes a different artifact, follow its actual release commit and verify the mapping with the owner.

## Staging handoff

Record the exact commit, CI run, journey steps, expected and observed results, old behavior preserved, owner, recovery command or runbook, stop threshold and observation window. Use synthetic data. Rehearse the reversal. Have a person verify the original report in staging. Do not use automated review results as deployment authorization. After a verified release, the owner closes the issue as completed and records any escapes.

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)
