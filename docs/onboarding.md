# A first lab for two engineers

Give two engineers the same passing test report. One plays the author. The other tries to find a case the author missed. A single counterexample can teach both people more about the design than another round of reading.

Allow 20 minutes, swap roles and use only the synthetic inputs below.

For a shorter session, start with the [five-minute local test](day-one.md#practice-the-local-test-in-five-minutes). The demo below uses its own fixture and leaves your project untouched.

## 1. Predict the failure

A visitor with an empty or whitespace-only name should see `Hello, Guest!`. Preserve nonblank names exactly. Write the expected output for each input before opening the code.

| Input | Expected |
|---|---|
| `"Ada"` | `"Hello, Ada!"` |
| `""` | `"Hello, Guest!"` |
| `"  Ada  "` | `"Hello,   Ada  !"` |

Run `python3 factory.py demo`. Inspect the diff and the four exit codes in the printed folder. Explain why a red acceptance check on the original is useful. An unrelated crash must not count as proof of the missing behavior.

## 2. Challenge a convincing patch

In a throwaway copy, find the `FIX` string in `factory.py`. Insert `name = name.strip()` directly before `if not name.strip():` at the same indentation. Run the demo again. The expected stop includes `changed nonblank input`. The old test covers Ada with no padding. The reviewer should add another counterexample and try again.

## 3. Bring your own patch

Use an unmodified checkout for the baseline. On Linux or macOS with Docker, pull the pinned image once, then keep the runner offline. The following uses a new temporary directory and writes only the proposed file there.

```sh
docker pull "$(python3 -c 'import json; print(json.load(open("pilot.json"))["image"])')"
trial=$(mktemp -d)
mkdir -p "$trial/candidate/examples/greeter/src"
cat > "$trial/candidate/examples/greeter/src/greeter.py" <<'PY'
def greet(name: str) -> str:
    displayed = name if name.strip() else "Guest"
    return f"Hello, {displayed}!"
PY
python3 factory.py check . "$trial/candidate" --design examples/design.json --out "$trial/evidence"
cat "$trial/evidence/change.diff"
```

The command reads only the editable paths from the candidate and uses tests from the baseline. It neither validates other files nor copies them into the result. Inspect the full diff in your own project. A local check cannot be used to authorize a factory draft. Repeat with a wrong display value and a new output path. A failure must prevent approval.

If you have two free cores and room for two 256 MiB containers plus overhead, you can add `--jobs 2` to `factory.py check`. See [the paired measurements](../benchmarks/README.md) before choosing. The default uses one worker.

The optional design check also records which of the four public examples passed before and after the edit. When you need to decide who should review, keep these two folders and the runner's digest. Continue from the [review exercise](review.md#rehearse-on-the-greeter) at the maintainer step. Skip that exercise if a peer is already required.

## 4. Hand off

Run `python3 tools/release.py examples/release.json`. Identify what can proceed independently and what needs a predecessor. The reviewer now explains the change without the author.

- What does the user see before and after? Which input would reverse your decision?
- What did the tests skip? Who can validate those paths in staging?
- How will you know a release went wrong? Who can revert it?
- What piece of this exercise should the next pair be able to run in one command?

Finish when the second engineer can reproduce the failure and repair without assistance. Keep a synthetic fixture and a short handoff in the appropriate private project. Never paste internal examples into the public issue tracker.

Ready for a change beyond the greeter? [Investigate three failing tests](../benchmarks/report_case/README.md) from a real commit in this repository. The exercise keeps all twenty original cases and changes only how three of them set up the inputs.

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)
