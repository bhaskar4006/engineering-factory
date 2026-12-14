# Can you find the missing test?

[Engineering Factory](../../README.md) · [Try a real project](../../INSTALL.md) · [Guided practice](../../docs/tutorial.md)

Try this on GitHub. No installation, account or model required. The responses below come from a small Go service with three hand-written versions. You can [run the checks yourself](#try-the-check).

## The goal

Greet a visitor in Spanish when they ask for it. Everyone else should keep getting the English welcome.

Two proposed changes pass the same first two checks. Here’s the message each one returns.

| Request | Change A | Change B |
|---|---|---|
| `GET /welcome?name=Ada` | Hello, Ada! | Hello, Ada! |
| `GET /welcome?name=Ada&language=es` | ¡Hola, Ada! | ¡Hola, Ada! |

You can send one more request. Which one would distinguish these changes?

<details>
<summary>Get a hint from the implementation</summary>

Both changes inspect the same `language` parameter. Here are the two conditions from the [Go handler](handler.go).

```go
// Change A
return language != ""

// Change B
return language == "es"
```

Find a value for which these conditions disagree.

</details>

<details>
<summary>Reveal the third request and its result</summary>

Try a language the service has never supported.

```http
GET /welcome?name=Ada&language=xx HTTP/1.1
```

| Version | Response | Outcome |
|---|---|---|
| Original | Hello, Ada! | Preserves English |
| Change A | ¡Hola, Ada! | Breaks the fallback |
| Change B | Hello, Ada! | Preserves English |

Choose B for this contract. A replies in Spanish for every nonempty language code. A client that already sends an unsupported code would see a surprise change.

[Check the expected answers](../spec/welcome-behavior.json) · [Inspect all nine saved responses](responses.json)

</details>

<details>
<summary>See why counting passes can hide a regression</summary>

| Case | Original | Change A | Change B |
|---|---|---|---|
| No language supplied | Pass | Pass | Pass |
| Spanish requested | Fail | Pass | Pass |
| Unsupported language | Pass | Fail | Pass |
| Total | 2 of 3 | 2 of 3 | 3 of 3 |

Change A fixed one case and broke another. Its score stayed the same. The [test comparison](../../docs/junit.md) tracks individual cases, so the loss stays visible.

</details>

## Try the same investigation with an assistant

Copy this into any coding assistant. It contains everything the assistant needs.

```text
A service should greet visitors in Spanish only for language=es.
Other visitors should keep the English greeting.
A uses language != "". B uses language == "es".
Both pass the missing-language and Spanish tests.
Choose one more input that distinguishes A from B.
Predict each response, explain which behavior to preserve,
and tell me what remains untested. Do not run any code.
```

In a client that supports parallel work, [`factory-goal`](../../INSTALL.md) can ask one agent to trace the behavior and another to look for a counterexample. The coordinator compares their findings. You decide whether to ask for an implementation and test run.

## Try the check

From the factory root, use Python 3.11+ and Node 24 with built-in TypeScript support. No packages, credentials, background services or project changes are needed. The first command reads the [checked-in responses](responses.json), copies the trusted example into a temporary directory and runs the [TypeScript tests](client.test.mts). Pick a fresh output directory on each attempt.

```sh
python3 -IB examples/welcome/run.py --out reports/welcome-tests
python3 tools/junit.py compare reports/welcome-tests/baseline.xml reports/welcome-tests/regression.xml --details
```

The exercise succeeds when the two deliberate failures occur on the expected cases and the final repair passes. The comparison then returns `REGRESSION` and exit 1. The old and new builds both pass two cases, but the unsupported language lost its fallback. Compare the repair next.

```sh
python3 tools/junit.py compare reports/welcome-tests/baseline.xml reports/welcome-tests/candidate.xml --details
```

Expect `IMPROVED`, exit 0, two preserved passes, one fix and no lost cases. The client checks the status, content type, original response shape and value. The Node runner strips TypeScript annotations. Run your own type checker separately.

## Rebuild the provider responses

With a local Go toolchain installed, run the [handler](handler.go) against the three inputs in the [reviewed behavior](../spec/welcome-behavior.json). The handler receives the request arguments. Expected answers stay on the client side. Go's standard library invokes the handler in memory without opening a port. Use a fresh directory so earlier evidence stays intact.

```sh
mkdir -p reports
mkdir reports/welcome-go &&
  GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off CGO_ENABLED=0 go run examples/welcome/handler.go \
    < examples/spec/welcome-behavior.json > reports/welcome-go/replies.json &&
  python3 -IB examples/welcome/run.py --responses reports/welcome-go/replies.json \
    --out reports/welcome-go/tests
```

The example runner requires a byte-for-byte reproduction of its synthetic snapshot and exact named results for each revision. It only runs the bundled test, using Node's single-process mode to collect named test cases. Keep normal isolation and use the existing runner for your own software.

## Use the idea with your team

1. Agree on one changed behavior and one old behavior to preserve. Use the [human handoff](../../docs/spec.md#a-human-handoff-in-any-language) if ownership crosses a boundary.
2. Ask an independent consumer to pick a third case that a tempting implementation would fail. Keep it in an ordinary project test. A checklist by itself would miss this example.
3. Run your existing test suite on both revisions. Compare the [JUnit reports](../../docs/junit.md) if available. Inspect changed assertions, runner exits, error paths and the full suite selection before trusting a result.

This example uses synthetic inputs and three hand-written rules. Verify actual client versions, internationalization, network failures and staging behavior in the target system. The demonstration neither generates Go code nor publishes a pull request.
