# Retry one order or all three?

An AWS Lambda function receives **A, B, C** together from a standard Amazon SQS queue. It tries all three orders. Only B fails. Can we do less work and still save each order once?

**Try it first.** Open `examples/java-sqs/index.html` in your downloaded copy. Choose **Report B**, then switch partial retries off. Which order is missing?

**Run the check.** From the Factory root, use a JDK 17+ with source-file support. The [Java exercise](RetryLab.java) runs offline without Maven, AWS credentials or a deployment.

```sh
java examples/java-sqs/RetryLab.java
```

| After B fails | Retry | Record attempts | Orders saved |
|---|---|---:|---:|
| Handler throws | A, B, C | 6 | 3 |
| Handler reports B and the queue integration accepts partial failures | B | 4 | 3 |
| Handler reports B but the integration ignores the list | None | 3 | 2 |

**Reject the result with the fewest attempts.** The last case loses B. The deliberate `REJECT` line means the check caught it. The first two cases each use two simulated invocations. Fewer record attempts alone cannot establish AWS savings.

One possible delivery when the queue integration understands the handler's response

```mermaid
sequenceDiagram
    participant M as Lambda event mapping
    participant J as Java handler
    M->>J: A, B, C
    J-->>M: B failed
    Note over M,J: Partial retries enabled
    M->>J: B only
    J-->>M: Saved
```

Both the browser and Java model the setting internally. Editing the YAML leaves their results unchanged.

<details>
<summary>Optional · check the actual SAM fragment locally</summary>

From the Factory root, use Python 3.11+ with venv. The package install needs internet access. The [check](check_mapping.py) runs locally with a placeholder function and needs no AWS account. It never submits a stack.

```sh
lab=$(mktemp -d)
python3 -m venv "$lab/sam"
"$lab/sam/bin/python" -m pip install --only-binary=:all: aws-sam-translator==1.118.0 PyYAML==6.0.3
"$lab/sam/bin/python" -IB examples/java-sqs/check_mapping.py
```

Expect two `PASS` lines. The translator creates an event mapping with partial failures enabled. Deleting the setting in an in-memory copy removes it from the mapping. You still need to check your actual handler and deployed configuration.

</details>

## What to check in your project

1. **Check both sides.** The handler returns `{"batchItemFailures":[{"itemIdentifier":"B"}]}` using the SQS message ID. The [SAM configuration fragment](template.yaml) shows where to enable `ReportBatchItemFailures`. Review it alongside the handler. It is only an illustration.
2. **Try a duplicate.** The lab resends order 1 with a new message ID. A durable, atomic check on the business operation must prevent a second write. The lab uses an in-memory set for this demonstration.
3. **Keep failing B.** The lab stops after one retry and verifies that B remains eligible for retry. In your service test, check where persistent failures go (the dead-letter queue). Watch for missing orders, duplicate writes and growing message age. Stop on any regression.

This model skips serialization, timing and polling. An uncaught exception or timeout can fail the entire batch. **FIFO queues need different handling.** Stop at the first failure and report failed and unprocessed messages to preserve order.

[Lambda error handling](https://docs.aws.amazon.com/lambda/latest/dg/services-sqs-errorhandling.html) · [SAM event mapping](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/sam-property-function-sqs.html)
