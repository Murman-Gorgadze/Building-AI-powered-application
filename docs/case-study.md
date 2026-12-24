# FanReserve · Case Study

*DRAFT, 23 December 2026, written by Claude Code from the files in this repo. Murman and Tornike still have to check every sentence and rewrite the last section in their own words. Remove this line when that is done.*

## The problem
A fan who goes to football every week can lose out when the big match sells out. An organiser can hold seats back for loyal fans, but a held seat that nobody needed is lost money. We assumed that this choice is made by gut feeling today; we have not interviewed an organiser. FanReserve gives the operator a decision, a number of seats and the reasons.

## What we built
- **A decision with no model in it.** Fixed rules score each event and return RESERVE, WATCH or SKIP. The same event always gets the same answer, and every point is explained ([0001](decisions/0001-rules-not-a-model-for-decide.md)).
- **Questions in plain language,** in English or Georgian. The model picks a tool, our code checks the arguments and runs it, and the model explains the result.
- **A planner that waits.** It reviews a period and proposes holds. It has no tool that places one; only the operator's yes does that ([0012](decisions/0012-the-loop-has-no-tool-that-places-a-hold.md)).
- **A page** with all of this, and a memory the operator can see and delete.

It runs on made-up events, for one operator, on one machine. It is not connected to a ticketing system.

## What we delegated
Claude Code wrote most of the code, tests and documents. We chose what to build, set the limits (no push without asking, no new dependency without asking) and reviewed each other's pull requests. The [delegation log](delegation-log.md) has an entry for each piece of work from the team repo on.

What came back wrong, and what caught it:

| What was wrong | What caught it |
|---|---|
| The price of the wrong model, in the spec and the Design Review | reading the supplier's price list |
| A test that passed in CI and failed on Tornike's laptop, because of another library version | a teammate running it |
| A judge chosen after two easy answers. In a full run it gave no score for three answers and marked good ones down | reading the answers behind a score of 3 out of 10 |
| A 15 second limit that would not have stopped a slow model | the time column in our own log: one call had run 202 seconds |

## What we measured
- **The golden set found real mistakes.** On 11 December the first gate run on the pull request scored 5 of 10 and blocked the merge: the model had 400 tokens, spent them on thinking and answered nothing. With 4,000 it scored 9 of 10 ([gate proof](gate-proof.md)).
- **It also has a blind spot.** We told the agent to use its tools only when unsure, and the gate still passed: the model kept using them ([audit, A1](audit.md)).
- **We attacked our own product six times.** Two attacks worked. The flood of questions is fixed, with a test. The other is open: anyone who can start the program can type any operator's name ([red team](red-team.md)).
- **Free models disappear.** Our first judge was busy for days, the second was withdrawn. That is why every model name is now in one table, and why a second model answers when the first cannot.

Not measured: whether the rules are right. The weights are our own judgement, never tested against real sales.

## What we would change
*Suggestions from the log and the audit, for the two of us to keep, drop or rewrite:*
1. Test the rules against real past events before building anything around them.
2. Choose the judge the way we now do it, on answers whose verdict we know, from the start.
3. Do the labs in order. Memory and the approval step were built weeks after their labs.
4. Real sign-in, before anyone else uses it.
