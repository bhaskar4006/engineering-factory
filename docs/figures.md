# Share the tutorial

**A simple way to build better software with AI**

[Read the article](ideas.md) · [Copy the article text](ideas.txt) · [Open the ten-page PDF](engineering-factory.pdf) · [Get the cover](images/build-with-ai.png)

## Publish on LinkedIn

1. Open **Write article**. Copy the first line from [the plain text](ideas.txt) as the headline. Paste the rest as the body. Use the headings in the [illustrated version](ideas.md) as your guide.
2. Use [the cover](images/build-with-ai.png) and crop in the preview if needed. The short posts below also work with the cover alone.
3. Add the figures after the explanation under each heading. To save an image from GitHub, choose **Download raw file**. All seven PNGs are 1440 × 810. The PDF is another option for a document post.
4. Keep the simulation label with the results. Preview the post on a phone and check the links before publishing.

![A workflow for building software with AI. Define the goal, research and build, then observe the result and use it to refine the goal.](images/build-with-ai.png)

## Illustrations and alternative text

| Section | Download | Suggested alternative text |
|---|---|---|
| Run the research in parallel | [Independent questions](images/research-in-parallel.png) | One goal splits into two independent questions, then reunites in one test and one change. |
| Build locally and try to break it | [Checkout totals](images/check-the-contract.png) | A guarded update gives six correct totals. Separate steps give two. Disabling coupons gives zero. |
| The 37% rule and optimal stopping | [Hiring puzzle](images/when-to-choose.png) | With 1,000 candidates, observing the first 368 maximizes the chance of picking the best. Engineering experiments can revisit old ideas. |
| How much exploration is enough? | [Exploration budget](images/exploration-budget.png) | With 10, 32 or 37 distinct trials, explore broadly for 4, 12 or 14. The remaining trials refine promising approaches. |
| Who should review the change? | [Review decisions](images/review-by-risk.png) | A failed check stops the change. Critical or uncertain effects need a peer. A narrow low-risk change may qualify for an author decision. |
| What happened to the slow tests? | [Test the assumption](images/test-the-assumption.png) | The same scheduling proposal improved median time by 8.07% with missing setup time and worsened it by 5.08% when estimates included setup. |

## LinkedIn post

A simple workflow for building software with AI starts with a result a customer can recognize.

A shopper taps “Apply” twice when the connection drops. Should a \$5 coupon on a \$30 order leave a \$25 bill or a \$20 bill?

That question can guide the whole project. Ask one AI agent to trace the code and another to find a way the fix could fail. Let the evidence decide which idea survives. Check the receipt again after the release.

The illustrated guide shows how to budget experiments with the 37% rule, use formal verification for a critical promise and spend review time where a mistake would hurt most. Engineering Factory is one way to practice these ideas with Codex, Claude Code or Kiro.

What’s the \$25 receipt for your next feature?

https://github.com/bhaskar4006/engineering-factory/blob/main/docs/ideas.md

## Facebook post

A simple way to build software with AI is to agree on what success looks like before asking for code.

Imagine your phone loses signal as you use a coupon. You tap again. What should the receipt say? A single question turns into a lesson on how to find hidden mistakes, test competing ideas and check what customers actually get.

The illustrated tutorial includes a hiring puzzle, a checkout experiment and a surprising result from a simulated build.

https://github.com/bhaskar4006/engineering-factory/blob/main/docs/ideas.md

## WhatsApp message

A practical guide to building software with AI. Start with one customer goal, let AI explore options in parallel, test the best idea and follow it through release. Includes diagrams, a checkout example and a short explanation of the 37% rule.

https://github.com/bhaskar4006/engineering-factory/blob/main/docs/ideas.md

## Evidence behind the figures

- The [checkout exercise](contracts.md) compares every ordering of two reads and two decisions. Disabling every coupon deliberately breaks the customer promise.
- The [optimal stopping calculation](math.md#when-to-stop-looking) assumes random arrival, no ties and no recall. The software budget is a choice.
- The [saved build timings](../examples/iterations/ci/results.json) measure a simulation. The same [selected policy](../examples/iterations/ci/lock.json) is evaluated under different assumptions. See the [calculation](math.md#how-to-check-a-speedup) and [research appendix](appendix.md).
