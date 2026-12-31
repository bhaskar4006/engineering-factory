# Work that outlasts one session

Some goals do not fit in one conversation. Context fills, the day ends,
or the work spans several features that must land one at a time. The
factory answer is the same as everywhere else: state lives in files a
fresh session can read, not in a conversation only one session remembers.
This page follows [Anthropic's harness pattern for long-running
agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents):
a progress file plus a feature list with pass/fail, one feature at a
time, commit after each.

## Two files carry the state

**Feature list** (`features.json`): every feature the goal needs, each
with a description of done and `passes: false`. The list is written
before building starts and features are not removed or reworded to make
progress look better; a wrong feature is marked and explained in the
progress file. Only the `passes` value changes, and only after the
feature's check actually passes.

**Progress file** (`progress.md`): one entry per session — what was
attempted, what now passes, what broke, what the next session should do
first. Written for a reader with no memory of today.

## The loop

1. Start of session: read the progress file, the feature list, and
   `git log`. Run the existing checks before changing anything; if the
   tree is already broken, fixing that is the session's first feature.
2. Pick exactly one failing feature — the next one, not the easiest.
3. Build it the factory way: goal, approaches, evidence. Keep the change
   scoped to that feature.
4. Flip `passes` only when its check passes. Commit code, feature list,
   and progress entry together, so any commit is a clean hand-off point.
5. End the session even if context remains, when the feature is done.
   A fresh session with clean context beats a long session carrying
   stale assumptions.

## Rules that make it work

- One feature at a time. Half-finished features are where hand-offs fail.
- Never edit the feature list to pass. If a feature is wrong, say so in
  the progress file and let a human change the list.
- Commit after each feature, including failures worth keeping: a
  recorded dead end saves the next session from re-trying it.
- The progress file names the next step concretely: file, check, and
  the first command to run.
- A human reviews the feature list before the first session and can
  stop the loop at any commit; every commit is reviewable on its own.

Try it: [examples/long-running/](../examples/long-running/README.md)
contains a mid-flight sample — three features passing, two to go — and a
continuation exercise. A fresh session given only those files should be
able to do the next feature without asking what happened before. One
pass is evidence, not a guarantee.

## Hooks: checkpoints that survive compaction

Auto-compaction is where long sessions lose the thread: the summary
keeps the gist and drops the exact next step, the decision reasons, the
dead ends. Checkpoint hooks close that gap. They cannot write a good
checkpoint — only the agent knows what it did — so they do three
deterministic jobs: remind when the checkpoint is stale, re-inject it
after compaction or at session start, and verify freshness mechanically
so a stale handoff is labelled stale instead of silently trusted.

Opt in per project; hooks are silent everywhere else:

```sh
python3 tools/checkpoint.py init     # creates .factory/ templates
python3 tools/checkpoint.py stamp    # after writing checkpoint.md
python3 tools/checkpoint.py status   # fresh or stale, and why
```

State lives in `.factory/`: `features.json` and `progress.md` as above,
plus `checkpoint.md`, a bounded brief (goal, now, decisions, dead ends,
next, watch-outs; under 4,000 characters) overwritten each checkpoint
and committed with the feature. Never paste secrets into it. The
machine sidecar `checkpoint.json` is gitignored; `stamp` records it, so
a stamp means "the agent reviewed this checkpoint."

| Client | Wiring | What fires |
|---|---|---|
| Claude Code | plugin `hooks/hooks.json`, or `checkpoint.py install --client claude` | SessionStart (startup/resume/compact) re-injects; PreCompact steers the summary; Stop nudges once per staleness episode |
| Codex | `checkpoint.py install --client codex`, then trust via `/hooks` | SessionStart re-injects; PreCompact warns if stale (no summary-steering channel); Stop nudge off in v1 |
| Kiro | `checkpoint.py install --client kiro` | SessionStart and PostCompact re-inject; PreCompact steers; Stop nudges |

Safety rules, enforced by `tools/checkpoint.py` and its tests: no
network, no git writes, never commit, push, or edit feature state;
bounded injection (2,800 characters) with secret-shaped values
redacted; skip on `/clear`, which means clean slate; fail open, so a
broken hook never blocks a session; the Stop nudge fires at most once
per staleness episode and once per 30 minutes, so it cannot loop.
Disable by removing `.factory/`, disabling the plugin, or revoking
Codex hook trust. Windows paths are untested.

Hook references, checked 2026-12-30:
[Claude Code](https://code.claude.com/docs/en/hooks),
[Codex](https://developers.openai.com/codex/hooks),
[Kiro](https://kiro.dev/docs/hooks/types/). Sample state and the
simulated-compact exercise:
[examples/checkpoint-hooks/](../examples/checkpoint-hooks/README.md).

[All guides](README.md)
