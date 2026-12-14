# When a change crosses a package boundary

Two engineers may agree that a retry should be safe and still disagree about what the second request should return. Decide that behavior together. A single example often settles the design before anyone writes the wrong code.

For a straightforward fix within a known contract, a short issue, a counterexample, normal tests and the project’s review rules usually suffice. If your team already uses a [Kiro Spec](kiro.md), keep the decision there. Add detail only where another person or package depends on it.

| Situation | Smallest useful next step |
|---|---|
| A well-understood, reversible fix | Test the missing behavior and one thing that must stay the same. Use the [local check](onboarding.md) if it fits. |
| The request is ambiguous | Ask one question directly, or use `$factory-grill GOAL` in [Codex](codex.md) or `/factory-grill GOAL` in [Claude Code](claude-code.md) or [Kiro](kiro.md). Record the owner's actual decision. |
| A shared contract changes | Check who calls it. Agree on a compatibility check for each direct caller. Use this optional packet to track a small compatible slice. |
| A migration changes persistent data, identity, money or public compatibility | Ask the responsible engineers to design and approve stages, monitoring and recovery. The bounded implementation agent declines irreversible work. |

## Five-minute exercise

A request says “Show Guest for visitors without a name.” Should blankness change stored data, every API response, or only a display string? The [example design](../examples/design.json) chooses display only. A simpler patch that strips every string would silently change `" Ada "`.

```sh
python3 tools/catalog.py impact examples/catalog/catalog.json greeter
python3 tools/spec.py demo --out reports/ticket
```

The demo asks one question, checks the [worked answers](../examples/spec/greeter.json) and creates a new folder. The catalog has two direct consumers, `receipt-view` and `welcome-api`, plus two indirect ones. Trace them in the [system map](architecture.md).

- `decision.json` records the result and fingerprints. `DISCUSS` returns exit 1 and withholds context. `READY_FOR_PLAN` means the structure is complete. It cannot authenticate a human, verify a repository or establish that any test passed.
- `context.json` contains selected package and revision, contract and test references, dependency distances, role boundaries, a short design and two examples. It leaves out ownership fields, discussion notes and unselected examples. Treat all strings as private until inspected. Even package names or an example input can be sensitive.
- For an optional explanation, inspect the packet and its entire path yourself first. Invoke `$factory-map reports/ticket` or `/factory-map reports/ticket` from a trusted checkout. These commands read only the approved packet. The map's own Agent context export includes additional metadata such as team names and is a separate artifact.

## A human handoff in any language

You can plan an API, UI, Go, Java or TypeScript change using the same questions. Use the [behavior example](../examples/spec/welcome-behavior.json) and [reviewed answers](../examples/spec/welcome-handoff.json). A new locale changes a greeting. An old client must still read the original response shape.

```sh
python3 tools/spec.py check examples/spec/welcome-handoff.json \
  --design examples/spec/welcome-behavior.json \
  --catalog examples/catalog/catalog.json --out reports/welcome
```

Read the two output files. READY_FOR_HANDOFF means the people implementing the change have a scoped description and examples to check. The structure check runs no application code. A person must still verify the current checkout, the direct consumer and the actual results. In this example an older checkout client must display the same English response, and a Spanish client must see the translated message. Test the unsupported locale too. Only two selected examples travel in the optional context file.

Run the [Go and TypeScript exercise](../examples/welcome/README.md) to see why the third example matters. A plausible change passes both selected examples while breaking the fallback for another language.

| Artifact | Python candidate workflow | Human handoff |
|---|---|---|
| Design | [Small Python design](../examples/design.json) with issue, attempt limit and an approved `src.module.function` | [Behavior](../examples/spec/welcome-behavior.json) with `kind` set to `human`. Omit issue and attempts. |
| Entrypoint | Name of the approved editable Python function | A label like `GET /welcome`, `welcome.New` or `src/welcome.ts#format`. It is never executed. |
| Human review | A distinct person records an approved design | A distinct person settles the examples and changes the status from `draft` to `reviewed` |
| Completed answers | `READY_FOR_PLAN` can inform a separately approved plan | `READY_FOR_HANDOFF` can inform a [local Git comparison](change.md). Keep the project's usual build and release process. |

For your own human handoff use the same `init`, `grill` and `check` commands below with your private behavior file. Use one JSON object in `args` for an HTTP request, or plain values representing the user action. Put the expected result in `expected`. Never put credentials, real user data or executable commands into the packet. Review the final design first, then create a fresh spec template against that content. A draft keeps the decision open.

The map skill can read an inspected, limited context packet from either workflow. A human handoff never authorizes the Python runner, a candidate write or publication of a draft PR.

## Prepare a real change

Keep private artifacts outside public version control. Follow the [design guide](agent.md) and [catalog guide](catalog.md). Set the catalog's package revision to the actual Git base. A [discovery draft](discovery.md) needs a human to supply owners, contracts and missing runtime relationships. Keep one authoritative specification. Link the existing decision from the short answers and reuse the same tests.

```sh
# Substitute your trusted paths and package ID.
python3 tools/spec.py init --design design.local.json --catalog catalog.local.json \
  --package greeter --out feature.local.json
python3 tools/spec.py grill feature.local.json --design design.local.json --catalog catalog.local.json
```

Edit the answers locally. Ask one question per round, or use `--all` to see every open item. The structural check makes no model calls. A named person must verify whether answers are actually true.

1. Record an observed problem, a metric with baseline, target and window, a cheaper alternative and a recovery threshold.
2. Mark compatibility as `internal` or `backward-compatible` only after checking callers. Add a concrete check for each direct caller. A changed public contract may need an old and new client in the same staging test.
3. Set `preserved_case` and `changed_case` to different zero-based example indices. Record open decisions. Resolve them and confirm the design with an independent reviewer. If the design file changed, prepare a fresh template and reconcile the differences. Never paste a new hash over an old decision.
4. Set `reviewed_by` to the consenting reviewer in the approved design. Keep the actual review record in the team's trusted system. Use a fresh output directory.

```sh
python3 tools/spec.py check feature.local.json --design design.local.json \
  --catalog catalog.local.json --out reports/change-01
```

The bounded lane stops on affected dependency cycles, over 12 packages in either direction, context over 16 KiB, missing direct owners, a changed design, missing compatibility checks or a scope mismatch. A wider change can still proceed through ordinary human engineering.

## Carry a reviewed Python decision to a draft

These optional steps use the private, provider-backed [runbook](runbook.md). Each is a separate human decision. For ordinary development the preceding step is enough. The local packet is never automatically sent to a model. The normal scoped issue, design brief, public examples and source remain subject to provider review.

```sh
python3 tools/agent.py plan design.local.json --policy pilot.local.json \
  --spec feature.local.json --catalog catalog.local.json
```

After reviewing the plan, permissions and budget, authorize the builder attempts and two separate model critiques.

```sh
python3 tools/agent.py run design.local.json --policy pilot.local.json \
  --spec feature.local.json --catalog catalog.local.json \
  --approve 'PLAN_SHA256' --out runs/shared-01
```

The baseline must already pass the preserved example and fail the changed one. An inconsistency stops before the first model call. No candidate survives by improving one example while losing another. After inspecting the local change, verifying the caller tests separately and removing model credentials, a human may authorize the draft.

```sh
python3 factory.py --policy pilot.local.json draft runs/shared-01 \
  --design design.local.json --spec feature.local.json --catalog catalog.local.json \
  --approve 'EVIDENCE_SHA256'
```

The same inputs are checked again. The graph fingerprint covers the selected package, the upstream and downstream packages, their declared relationships, package owners, contract and test paths, and pinned revisions. A new downstream consumer or changed affected revision invalidates the old plan. An unrelated package owner change can leave it valid. A new commit to an affected repository changes its pin even if it edited an unrelated file. The exact Git base and issue still have to match. The catalog cannot discover unrecorded behavior or verify an external service automatically.

The packet cannot be attached retroactively. A shared change always needs a human peer. Verify the actual consumers, end-to-end behavior and rollout outside this single-function exercise. See the [source comparison](spec-research.md) for when to use a different process.

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)
