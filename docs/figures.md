# What if AI tested its own ideas?

[Read the illustrated article](ideas.md), [download the four-page PDF](engineering-factory.pdf) or [copy the plain text](ideas.txt). For LinkedIn, use the first line as the title and the rest as the body. Add the three figures at the headings below. Open each image and choose **Download raw file**. The PNG files are 1440 × 810 pixels.

| Heading | Image | Suggested alternative text |
|---|---|---|
| Can the test itself be wrong? | [Checkout](images/check-the-contract.png) | Six request orders give six correct totals with a guarded update, two with separate checks and none with coupons disabled. |
| How long should you explore? | [Hiring puzzle](images/when-to-choose.png) | With 1,000 candidates in random order, observing the first 368 maximizes the chance of choosing the best one. |
| When a speedup disappears | [Build simulation](images/test-the-assumption.png) | The same schedule saved 8.07% when setup was missing from time estimates and cost 5.08% when setup was included. |

The [workflow graphic](images/goals.png) is a portrait alternative for a single-image post.

## LinkedIn post

A simple workflow for building software with AI starts with a goal and a rule that must hold.

Let AI propose a solution. Give a separate check the power to reject it. Try the winner on fresh examples. Follow the change into production and check the customer’s experience.

Engineering Factory brings those steps together for Codex, Claude Code and Kiro. Each project has its own session. Where supported, two agents investigate in parallel and one coordinator brings the results back.

The most interesting lesson came from a scheduling experiment. The same idea saved time under one assumption and lost time under another. Finding out before a rollout was the useful result.

Which assumption would you test first?

https://github.com/bhaskar4006/engineering-factory

## Short post for WhatsApp or Facebook

A simple way to build software with AI. Set a goal, let AI explore ideas, test the best one on fresh examples and check what customers actually receive. Engineering Factory includes a hands-on checkout example and a way to work on separate projects in parallel.

https://github.com/bhaskar4006/engineering-factory

## Evidence behind the figures

- The [checkout simulation](contracts.md) compares every order of two reads and two decisions. The “disabled” column is a deliberately broken alternative in the interactive exercise.
- The hiring curve uses the [classic cutoff calculation](iterations.md#compare-with-the-secretary-problem). With `n` candidates and `r` observations, the probability is `(r/n) × sum(1/k for k = r…n−1)` for `0 < r < n`. With no observations the first candidate wins with probability `1/n`. Skipping everyone gives zero.
- For each group in the [saved measurements](../examples/iterations/ci/results.json), compute `100 × (before − after) / before` per pair and take the median. Positive means faster. Both conditions evaluated the same [selected policy](../examples/iterations/ci/lock.json). The simulation measured scheduling ideas, not AI model performance.

[Research references](appendix.md) · [Check the examples](validation.md)
