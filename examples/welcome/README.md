# Will the old client still work?

A visitor can now request a Spanish welcome. The product owner wants the original English fallback for every other language. A tempting change translates whenever the request contains **any** language. The two cases given to the implementer pass. A third case exposes the regression.

| Request to `GET /welcome` | Expected message | Baseline | Any language triggers Spanish | Only `es` triggers Spanish |
|---|---|---|---|---|
| `name=Ada` | Hello, Ada! | Pass | Pass | Pass |
| `name=Ada&language=es` | ¡Hola, Ada! | Fail | Pass | Pass |
| `name=Ada&language=xx` | Hello, Ada! | Pass | Fail | Pass |

## Try the check

From the factory root, use Python 3.11+ and Node 24 with built-in TypeScript support. No packages, credentials, background services or project changes are needed. The first command reads the [checked-in responses](responses.json), copies the trusted example into a temporary directory and runs the [TypeScript tests](client.test.mts). Pick a fresh output directory on each attempt.

```sh
python3 -IB examples/welcome/run.py --out reports/welcome-tests
python3 tools/junit.py compare reports/welcome-tests/baseline.xml reports/welcome-tests/regression.xml --details
```

The exercise succeeds when the two deliberate failures occur on the expected cases and the final repair passes. The **comparison** then returns **REGRESSION** and exit 1. The old and new builds both pass two cases, but the unsupported language lost its fallback. Compare the repair next.

```sh
python3 tools/junit.py compare reports/welcome-tests/baseline.xml reports/welcome-tests/candidate.xml --details
```

Expect **IMPROVED**, exit 0, two preserved passes, one fix and no lost cases. The client checks the status, content type, original response shape and value. The Node runner strips TypeScript annotations. Run your own type checker separately.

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
