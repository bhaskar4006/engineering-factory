# A simple way to check a change

**Define the outcome → Research + Build → Observe**

Take a change from a user's problem to a result someone else can check. You can do this with your usual editor, tests and release process. **No assistant, skills or new meeting required.**

## Try it on your next change

1. **Define the outcome.** What should a person be able to do? What must keep working? How will you check both after release?
2. **Show the failure.** Reproduce it on the current version. Keep one example of something that already works.
3. **Challenge the fix.** Try the smallest reversible change. Make one plausible mistake on purpose in a safe test. If the test stays green, improve the test.
4. **Match review to risk.** Follow your team's rules. Get an independent engineer involved when a change could lose data, break a caller or be hard to undo.
5. **Check what shipped.** Match the release to the running version. Try the user’s action again. Know who will stop or reverse the rollout if it gets worse.

For a routine fix, a test and a few words in the existing pull request may be enough.

## A review comment I’d trust

> We want to show “Guest” for a blank name. Two fixes passed three of four tests. One stripped spaces from a name the user had already saved. The final patch checks for a blank name and leaves real names alone. All four tests pass locally. Please try a saved name in the app before release.

The useful part is the **wrong version the test caught**. Keep the test, so the next person can spot the same mistake.

For other stacks, [check which clients still work](../examples/welcome/README.md) or [test a Java retry with AWS Lambda and SQS](../examples/java-sqs/README.md).

## When research can run alongside the build

Give one person the smallest fix. Give another the question most likely to change it. For example, a peer can check how the mobile app displays the saved name while you fix the service. Agree on the input, time limit and the result that would make you stop. Compare results before merging. [Try the three-tab workflow](parallel-work.md).

## Improve how you build

If a slow check keeps blocking the team, try a different order on earlier builds. Compare the time to the first failure while running every required check. Try the winner on a new build before adopting it.

**Set a limit before you start.** A small fix might need a single try. For a broader search, borrow a rule of thumb from the [secretary problem](iterations.md). Measure at least 37% of your budget of distinct options, rounded up, before narrowing the search. With ten options, try four. Count retries separately, keep the best working change and reserve a fresh test.

Leave behind one useful thing the next engineer can run or reuse. A test that rules out a tempting shortcut counts. So does a well-supported decision to leave the code alone.

[Try the example](../README.md#try-it-in-two-minutes) · [Review a change](review.md) · [Follow a release](pipeline.md) · [Optional skills](day-one.md)
