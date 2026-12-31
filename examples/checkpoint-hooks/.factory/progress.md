# Progress

## Session 1

Built F1 greet by name and F2 default guest name in `src/greeter.py`.
Both checks pass; committed with feature list and this entry.

Next: F3 reject blank input.

## Session 2

F3 done: `greet('   ')` raises `ValueError`. Note: stripping happens
before the guest default, so `greet('')` also raises instead of greeting
the guest — that is intended; F2 covers the no-argument call only.
Existing checks re-run green before and after.

Next: F4 localize greeting. Start: run
`python3 -m pytest tests/test_greet.py`, then add a `locale` parameter
to `greet()` in `src/greeter.py` supporting `en` and `es`. Do not touch
F5 yet.
