# Engineering Factory

Use **Claude Code, Codex or Kiro** to turn a requirement into a test, compare fixes and check what reached production. Keep your team's code, tools and release rules.

**[Start in your own project](docs/day-one.md)** · [Choose a feature](docs/tools.md) · [See what was tested](docs/validation.md)

## Three orders arrive. One fails. What should retry?

A Java worker on AWS Lambda receives A, B and C from an Amazon SQS queue. Only B fails. Your goal is to save every order once with less repeated work.

### 1. Try the example

In a **terminal**, download the project.

```sh
git clone https://github.com/bhaskar4006/engineering-factory.git
cd engineering-factory
```

Open `examples/java-sqs/index.html` from the downloaded folder in your browser. Choose **Report B**, then switch partial retries off. Watch what happens to B. This local simulation needs no account or installation.

### 2. Ask your assistant to explain it

Review the [Java model](examples/java-sqs/RetryLab.java) and [AWS setting](examples/java-sqs/template.yaml) first. Start one client in this folder. Use your approved account. Model usage can cost money.

**[Claude Code](docs/claude-code.md) or [Kiro](docs/kiro.md)** — start `claude`, open Kiro IDE or run `kiro-cli --v3 --agent factory-guide`. In **chat**, select

```text
/factory-research files examples/java-sqs/RetryLab.java examples/java-sqs/template.yaml -- Which retry loses B?
```

**[Codex](docs/codex.md)** — start `codex`. In **chat**, select

```text
$factory-research files examples/java-sqs/RetryLab.java examples/java-sqs/template.yaml -- Which retry loses B?
```

Missing command? Reopen the project root and check the guide for your client. Allow only the two selected reads. Look for a test that fails if the worker reports B but the queue ignores it.

### 3. Check the answer

Back in a **terminal** in `engineering-factory`, use JDK 17 or newer.

```sh
java examples/java-sqs/RetryLab.java
```

| Local result | Attempts | Orders saved |
|---|---:|---:|
| Retry all three | 6 | 3 |
| Retry only B | 4 | 3 |
| Report B with partial retries off | 3 | 2 |

**The fewest attempts lose an order.** The final `REJECT` means the check caught it. Java models the three cases. [Verify the AWS configuration separately](examples/java-sqs/README.md).

## Take it to work

[Add three planning skills](docs/day-one.md) · [Work in parallel](docs/worktrees.md) · [Review a change](docs/review.md) · [Follow a release](docs/pipeline.md)

The optional automated writer covers small Python changes. People own approvals, merges and deployments. No hooks or schedules are installed. Keep private data outside this public repository.

For a different offline exercise, run `python3 start.py` with Python 3.11+. Open the printed page, compare two name fixes and choose **Reveal the decision and final patch**.

[Why these features](docs/why.md) · [Comparisons and acknowledgments](docs/appendix.md) · [MIT](LICENSE)
