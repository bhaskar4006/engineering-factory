import java.util.HashSet;
import java.util.List;
import java.util.Set;

// Local model of a standard SQS queue. One initial delivery and at most one retry.
class RetryLab {
    record Message(String id, String order) {}
    enum Policy { WHOLE, PARTIAL, MISSING_MAPPING }

    static final Message B = new Message("B", "order-2");
    static final List<Message> BATCH = List.of(
        new Message("A", "order-1"), B, new Message("C", "order-3"));

    // Stand-in for a durable, atomic business operation shared across invocations.
    final Set<String> processed = new HashSet<>();
    int attempts;
    int writes;

    List<Message> deliver(List<Message> batch, boolean failB, Policy policy) {
        Set<String> failedIds = new HashSet<>();
        for (Message message : batch) {
            attempts++;
            if (failB && message.id().equals("B")) {
                failedIds.add(message.id());
            } else if (processed.add(message.order())) {
                writes++;
            }
        }

        // Which records become eligible for retry after this invocation?
        if (failedIds.isEmpty()) return List.of();
        return switch (policy) {
            case WHOLE -> batch;        // Handler throws after attempting every record.
            case PARTIAL -> batch.stream().filter(m -> failedIds.contains(m.id())).toList();
            case MISSING_MAPPING -> List.of();  // Normal return, failure list ignored.
        };
    }

    static void check(boolean ok, String reason) {
        if (!ok) throw new AssertionError(reason);
    }

    static void compare(Policy policy, List<Message> expectedRetry, int expectedAttempts) {
        RetryLab run = new RetryLab();
        var retry = run.deliver(BATCH, true, policy);
        check(retry.equals(expectedRetry), "Unexpected retry selection");
        check(run.deliver(retry, false, policy).isEmpty(), "Retry did not recover");
        check(run.attempts == expectedAttempts, "Unexpected work");
        check(run.processed.equals(Set.of("order-1", "order-2", "order-3")), "Lost order");
        check(run.writes == 3, "Duplicate write");
        System.out.printf("%s attempts=%d writes=%d%n", policy, run.attempts, run.writes);

        // Same business operation, different SQS message ID.
        var replay = run.deliver(List.of(new Message("D", "order-1")), false, policy);
        check(replay.isEmpty() && run.writes == 3, "Replay was retried or written twice");
    }

    public static void main(String[] args) {
        compare(Policy.WHOLE, BATCH, 6);
        compare(Policy.PARTIAL, List.of(B), 4);

        RetryLab stuck = new RetryLab();
        var retry = stuck.deliver(BATCH, true, Policy.PARTIAL);
        check(stuck.deliver(retry, true, Policy.PARTIAL).equals(List.of(B)), "Lost failure");
        check(stuck.writes == 2, "Unsuccessful order was written");

        RetryLab broken = new RetryLab();
        var missing = broken.deliver(BATCH, true, Policy.MISSING_MAPPING);
        check(missing.isEmpty() && broken.attempts == 3 && broken.writes == 2
            && !broken.processed.contains("order-2"), "Missing negative control");
        System.out.println("REJECT missing mapping: B was lost despite fewer attempts");
    }
}
