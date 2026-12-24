# Pattern Journal · Tornike111 · Weeks 10 to 14

*Weeks 1 to 4 are in [hw1](../../hw1/Tornike111/journal.md), Weeks 5 to 7 in [hw2](../../hw2/Tornike111/journal.md).*

## Week 10 · Fallback Chain

*Written 25 December 2026, after the week, drafted by Claude Code and confirmed by me.*

When a model is busy, slow or withdrawn, `src/router.py` asks a second one, and if both fail the operator gets a clear message. Murman delegated it to Claude Code, and I approved it in #28. In Murman's live runs of 24 December the second model answered all 16 times the first was busy.

## Week 11 · Golden Set Gate

*Written 25 December 2026, after the week, drafted by Claude Code and confirmed by me.*

Ten test questions must score at least 70% before a change to the product code can merge. The first run in #21 scored 5 of 10 and blocked us: the model used its 400 tokens on thinking and gave empty answers. I raised the limit to 4,000 with Claude Code's help, and the next run scored 9 of 10.

## Week 12 · Least-Privilege Deployment

*Written 25 December 2026, drafted by Claude Code from my red-team notes.*

I attacked our own product six times (`docs/red-team.md`). Number 5 worried me most: I typed another operator's name and got the fan list, because nothing proves who typed it, and that stays open until we have real sign-in. Claude Code wrote up the results; I fixed the other attack that worked, the flood, in #24, with a test that failed before the fix and passes now.

## Week 13 · Portable Core

*Written 25 December 2026, drafted by Claude Code and confirmed by me.*

Before Lab 11, three files named a model; now only `src/providers.py` does, and `tests/test_seam.py` fails if a name appears anywhere else. Murman delegated the code to Claude Code, and I approved it in #28. I saw it work in my own pull request #29, where the live check ran on our free `backup` model and scored 8 of 10.

## Week 14 · Pattern review: one system

*Written 25 December 2026, drafted by Claude Code.*

Every offline test of the hold planner passed, but with a real model it stopped halfway: the model checked one event per turn and ran out of its 6 turns. The parts worked, the whole system did not, and it failed safely: no plan, nothing placed. I delegated the fix to Claude Code in #29: 12 turns, and a prompt that asks the model to group its calls. Then I ran it live myself: both expected holds proposed in 4 turns, and when the first model was busy the second took over. So grouping the calls helped here, not the higher limit, and one good run does not prove it is reliable.
