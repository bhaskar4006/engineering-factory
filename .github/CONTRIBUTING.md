# Contributing to Engineering Factory

A useful first contribution is a test that would have changed a decision. You can also fix one confusing step in a guide, try a skill on a different stack or share a reproducible setup problem.

[Report a problem or share a case](https://github.com/bhaskar4006/engineering-factory/issues/new?template=feedback.md) · [Try the sample](../examples/welcome/README.md) · [Find the skills](../docs/tutorial.md#open-the-instructions)

## Share a small case

1. Describe the outcome and one behavior that should stay the same.
2. Use an invented input that distinguishes a working change from a plausible mistake.
3. Give the expected result, what happened and the smallest step that reproduces it.

Issues and pull requests are public. Use synthetic data. Leave out credentials, private links, customer information and full logs. Check that any files you include can be shared publicly.

Repo instructions mirror each other: `AGENTS.md` at the root and `.claude/CLAUDE.md` for Claude Code; edit both together. Canonical skill source is `skills-src/`; edit it (or `skills-src/clients/*.yaml`), run `python3 tools/generate_skills.py`, and commit the regenerated copies — never hand-edit a generated copy.

## Check a change

Use Python 3.11+ and Git from the repository root on macOS or Linux. For a documentation fix, follow the changed steps in a disposable folder and check the links. For code, start with the nearest test.

| If you changed | Focused check |
|---|---|
| The tutorial or its links | `python3 -m unittest tests.test_tutorial tests.test_verify` |
| Installation | `python3 -m unittest tests.test_agent_setup tests.test_goal_install` |
| Assistant instructions | `python3 -m unittest tests.test_codex_skills tests.test_claude_skills tests.test_portable` |
| The welcome example | `python3 -m unittest tests.test_welcome` |

Run `python3 verify.py` for the [full offline suite](../tests/README.md). Tell reviewers which checks passed, failed or were skipped. If you tried an assistant, include its name and version and distinguish a live session from a check of the instruction files.

## Open a pull request

Keep it focused on one outcome. Show how you reproduced the problem and what now happens for the original case and the new one. A short before-and-after description is enough for a small change.

[Back to the project](../README.md) · [How the Factory works](../docs/why.md) · [MIT license](../LICENSE)
