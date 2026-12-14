# Share “What if AI tested its own ideas?”

[**Download the complete sharing kit (.zip)**](https://raw.githubusercontent.com/bhaskar4006/engineering-factory/main/share/engineering-factory-share-kit.zip) · [Open the illustrated article](ideas.md) · [Copy the LinkedIn text](ideas.txt) · [Copy the short posts](../share/posts.txt)

If your browser blocks the direct download, [open the ZIP on GitHub](../share/engineering-factory-share-kit.zip) and choose **Download raw file**. You can also use the files below one at a time. [Start the lesson](tutorial.md) · [All guides](README.md)

## Open or print the article

1. Extract the entire ZIP. Open `index.html` from the extracted folder. The article, pictures and practice examples work offline. Online references need an internet connection.
2. Choose **Read the article**. To make a PDF, use **Print** in your browser, then **Save as PDF**. Use `⌘P` on a Mac or `Ctrl+P` on Windows or Linux.
3. To copy the article, open `linkedin-article.txt` in the kit or use [the raw text](https://raw.githubusercontent.com/bhaskar4006/engineering-factory/main/docs/ideas.txt). On [GitHub](ideas.txt), choose **Copy raw file**. The text starts with the headline.

## Publish on LinkedIn

1. Choose **Write article**. Use the first line of the text as your headline. Paste the remaining paragraphs into the body.
2. Insert the [opening graphic](images/what-if-ai-tested-its-own-ideas.png) **first**, above the opening question. It is a portrait image (1320 × 1720). If the banner crops it, keep the full image in the article body. An optional [wide banner](images/build-with-ai.png) is included.
3. Add the other six figures beside the matching explanations. Use the [illustrated article](ideas.md) for placement and the captions below as alternative text. On GitHub, use **Download raw file** for the original image.
4. Keep the word **simulation** next to the timing results. Preview the article on a phone, test the links, then publish when ready.

[LinkedIn post](#linkedin-post) · [Facebook post](#facebook-post) · [WhatsApp message](#whatsapp-message)

## Illustrations and alternative text

| Section | Download | Suggested alternative text |
|---|---|---|
| Opening | [What if AI tested its own ideas?](images/what-if-ai-tested-its-own-ideas.png) | One customer goal goes to a coordinator. Research and testing run in parallel and return one result. |
| 2. Give one goal | [Independent questions](images/research-in-parallel.png) | One goal splits into two independent questions, then reunites in one test and one change. |
| 5. Test the test | [Checkout totals](images/check-the-contract.png) | A guarded update gives six correct totals. Separate steps give two. Disabling coupons gives zero. |
| 6. Why 37%? | [Hiring puzzle](images/when-to-choose.png) | With 1,000 candidates, observing the first 368 maximizes the chance of picking the best. Engineering experiments can revisit old ideas. |
| 6. Explore and refine | [Exploration budget](images/exploration-budget.png) | With 10, 32 or 37 distinct trials, explore broadly for 4, 12 or 14. The remaining trials refine promising approaches. |
| 7. Review by risk | [Review decisions](images/review-by-risk.png) | A failed check stops the change. Critical or uncertain effects need a peer. A narrow low-risk change may qualify for an author decision. |
| 9. Slow tests | [Test the assumption](images/test-the-assumption.png) | The same scheduling proposal improved median time by 8.07% with missing setup time and worsened it by 5.08% when estimates included setup. |

## LinkedIn post

```text
What if AI tested its own ideas?

A simple way to build software with AI starts with a question anyone can answer.

A shopper uses a $5 coupon on a $30 order. The connection drops. They tap again. What should the receipt say?

That $25 receipt gives the team a goal, a test and a way to check the release. One agent traces the calculation. A second tries to break it. The team can see where the first idea fell short.

The illustrated lesson shows when to explore more ideas, what the 37% rule really means, and how to check a promise across every possible step in a small model. It ends with a simulation where one changed assumption turns a speedup into a slowdown.

Engineering Factory is an open-source way to try it. The pattern works with any coding harness. Skills are included for Codex, Claude Code and Kiro. Herdr is the preferred terminal for working on several projects.

What would your team put on its receipt?

https://github.com/bhaskar4006/engineering-factory/blob/main/docs/ideas.md
```

## Facebook post

```text
What if AI tested its own ideas?

You tap “Apply” on a coupon. The phone freezes. You tap again. Should the shop take the money off twice?

That everyday moment becomes a lesson in building software with AI. Follow two investigators, try a hiring puzzle and see why a promising fix can still be wrong.

Use the ideas with any coding harness. Engineering Factory includes skills for Codex, Claude Code and Kiro. Herdr is the preferred terminal, and the story works without installing anything.

https://github.com/bhaskar4006/engineering-factory/blob/main/docs/ideas.md
```

## WhatsApp message

```text
What if AI tested its own ideas? Follow one coupon from a double tap to a verified fix. This illustrated guide covers parallel research, the 37% rule and how to check a release. Use any coding harness. Engineering Factory includes Codex, Claude Code and Kiro skills, with Herdr as the preferred terminal.

https://github.com/bhaskar4006/engineering-factory/blob/main/docs/ideas.md
```

## Evidence behind the figures

- The [checkout exercise](contracts.md) compares every ordering of two reads and two decisions. Disabling every coupon deliberately breaks the customer promise.
- The [optimal stopping calculation](math.md#when-to-stop-looking) assumes random arrival, no ties and no recall. The software budget is a choice.
- The [saved build timings](../examples/iterations/ci/results.json) measure a simulation. The same [selected policy](../examples/iterations/ci/lock.json) is evaluated under different assumptions. See the [calculation](math.md#how-to-check-a-speedup) and [research appendix](appendix.md).

[All guides](README.md) · [Try the skills and agents](tutorial.md#open-the-instructions)
