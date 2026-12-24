# FanReserve · Case Study

*DRAFT, 23 December 2026, written by Claude Code from the files in this repo, and compared with them again by Claude Code on 25 December. Murman and Tornike still have to check every sentence and rewrite the last section in their own words. Remove this line when that is done.*

## The problem
A fan who goes to football every week can lose out when the big match sells out. An organiser can hold seats back for loyal fans, but a held seat that nobody needed is lost money. We assumed that this choice is made by gut feeling today; we have not interviewed an organiser. FanReserve gives the operator a decision, a number of seats and the reasons.

## What we built
- **A decision with no model in it.** Fixed rules score each event and return RESERVE, WATCH or SKIP. The same event always gets the same answer, and every point is explained ([0001](decisions/0001-rules-not-a-model-for-decide.md)).
- **Questions in plain language,** in English or Georgian. The model picks a tool, our code checks the arguments and runs it, and the model explains the result.
- **A planner that waits.** It reviews a period and proposes holds. It has no tool that places one; only the operator's yes does that ([0012](decisions/0012-the-loop-has-no-tool-that-places-a-hold.md)).
- **A page** with all of this, and a memory the operator can see and delete.

It runs on made-up events, for one operator, on one machine. It is not connected to a ticketing system.

## What we delegated
Claude Code wrote most of the code, tests and documents. We chose what to build, set the limits (no push without asking, no new dependency without asking) and reviewed each other's pull requests. The [delegation log](delegation-log.md) has an entry for most pieces of work from the team repo on; the red-team session of 13 December is in the [audit](audit.md) instead.

What came back wrong, and what caught it:

| What was wrong | What caught it |
|---|---|
| The price of the wrong model, in the spec and the Design Review | reading the supplier's price list |
| The agent added a dependency and wrote the CI file, although our rules said to ask first | our own AGENTS.md rules; it was flagged in the pull request |
| A test that passed in CI and failed on Tornike's laptop, because of another library version | a teammate running it |
| A judge chosen after two easy answers. In a full run it gave no score for three answers and marked good ones down | reading the answers behind a score of 3 out of 10 |
| The planner's own summary called a Tuesday "Wed". Code writes the summary now | using the page with a real model; every offline test had passed |
| A 15 second limit that would not have stopped a slow model | the time column in our own log: one call had run 202 seconds |

## What we measured
- **The golden set found real mistakes.** On 11 December the first gate run on the pull request scored 5 of 10 and blocked the merge: the model had 400 tokens, and on four questions it spent them all on thinking and answered nothing. With 4,000 it scored 9 of 10 ([gate proof](gate-proof.md)).
- **Another model makes other mistakes.** On 25 December the free `backup` model scored 8 of 10 ([run 51665577775](https://github.com/Murman-Gorgadze/Building-AI-powered-application/actions/runs/51665577775)). One question was never answered, because the model was busy. In the other, an operator types "sold 0.85" and means 85%. The model used 0.85%, answered WATCH with no seats instead of RESERVE with 5,000, and asked if we meant 85%.
- **It also has a blind spot.** We told the agent to use its tools only when unsure, and the gate still passed: the model kept using them ([audit, A1](audit.md)).
- **We attacked our own product six times.** Two attacks worked. The flood of questions is fixed, with a test. The other is open: anyone who can start the program can type any operator's name ([red team](red-team.md)).
- **The planner works, but it is not proven reliable.** On 24 December it finished one run out of two on the page. The other ran out of its 6 turns and placed nothing. We raised the limit to 12 and asked the model to group its calls ([#29](https://github.com/Murman-Gorgadze/Building-AI-powered-application/pull/29)). In the one live run since then it proposed both expected holds in 4 turns and about 17 seconds. So grouping the calls helped that run, not the higher limit. The first model was busy once, and the second one took over.
- **Free models disappear.** Our first judge was busy for days, the second was withdrawn. That is why every model name is now in one table, and why a second model answers when the first cannot.

Not measured: whether the rules are right. The weights are our own judgement, never tested against real sales.

## What we would change
*Drafted by Claude Code from the log and the audit. Point 1 starts from Tornike's own note in the audit (A2, g1).*
1. **Measure the real speed of sales.** Our rule divides the percentage sold by the days left until the event. It does not know when tickets went on sale, so 85% sold in one week and 85% sold in two months get the same score. We would store the first day of sales and use it.
2. **Test the rules on real past events first.** We tested the code and the model carefully, but never whether the scores are right.
3. **Try real models earlier.** Every offline test of the planner passed, and it still failed in one of its first two live runs on the page.
4. **Choose the judge on answers whose verdict we know, from the start.** We picked one after two easy answers and had to replace it the same day.
5. **Add real sign-in before anyone else uses it.** Today anyone who can start the program can type any operator's name.
