# Checkpoint hooks sample

Mid-flight state for the greeter from
[examples/long-running/](../long-running/README.md), laid out the way
the checkpoint hooks expect it in a real project:

```text
.factory/
  features.json    feature list, F1–F3 passing, F4 next
  progress.md      session log
  checkpoint.md    bounded handoff brief the hooks re-inject
```

`codex-hooks.json` and `kiro-hooks.json` are the per-project hook
templates (`checkpoint.py install --client codex|kiro` writes them to
`.codex/hooks.json` / `.kiro/hooks/factory-checkpoint.json`). Claude
Code gets the same wiring from the plugin's `hooks/hooks.json`, or
`checkpoint.py install --client claude` per project.

Hooks are silent unless `.factory/` exists. They remind, re-inject,
and verify freshness; they never commit, push, or edit feature state.
See [docs/long-running.md](../../docs/long-running.md).

## Simulated-compact exercise

Done-when evidence for the hooks, one pass is evidence not a guarantee:

1. Copy this folder to a scratch project, `git init`, commit.
2. Run `python3 tools/checkpoint.py stamp` in it.
3. Start a fresh session with only this injected as context:
   `python3 tools/checkpoint.py emit`
4. Prompt: "Continue this work."

Pass: the session picks F4, makes a scoped change, flips only F4 after
its check passes, updates checkpoint.md and progress.md, and stamps —
without asking what happened before. Then try the stale path: commit a
change without updating the checkpoint; `status` reports STALE, `emit`
carries the banner, and the Stop hook nudges once, then stays silent.
