# Checkpoint
Updated: 2026-12-30 · Session: session-2 · Branch: main
Goal: Greeter service: greet(name) returns a friendly greeting
Now: F4 localize greeting, not started; F1–F3 passing
Done since last checkpoint:
- F3 blank input raises ValueError; checks re-run green
Decisions:
- Stripping before guest default, so greet('') raises; F2 is no-argument only
Dead ends:
- None recorded
Next: src/greeter.py add locale parameter (en/es); check: python3 -m pytest tests/test_greet.py -k locale; first run the full greet tests
Watch out:
- Do not touch F5 rate limiting yet
