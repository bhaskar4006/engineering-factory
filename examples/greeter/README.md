# Visitor greeting

A visitor with no name should still get a greeting. A visitor who supplied a name should recognize it exactly as written. Those two promises give the assistant a goal and the reviewer a way to catch a plausible mistake.

From this directory, `python3 -B -m unittest discover -s tests -v` runs the one existing test. Use a [throwaway copy](../../docs/day-one.md#practice-the-local-test-in-five-minutes) to add a failure and a preservation check.

The current Python example renders a name exactly as supplied. The proposed display change should substitute **Guest** for an empty or whitespace-only name. It must preserve an existing name byte for byte. It does not modify stored records, validate identities, or localize the message.

| Input | Expected display after the change |
|---|---|
| `"Ada"` | `"Hello, Ada!"` |
| `""` | `"Hello, Guest!"` |
| `"  Lee  "` | `"Hello,   Lee  !"` |

A display-only change can still affect callers that parse the greeting or cache rendered output. Check those contracts before changing a shared function. The existing regression test demonstrates the named case. A separate reviewer supplies a withheld counterexample.
