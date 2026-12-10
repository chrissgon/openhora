# The shape of a weekly analysis

A worked example, with fictional names and figures. Read it at step 7; the template in `SKILL.md` is the contract, this shows how a week reads when it is filled in.

## One week's table

```markdown
## Week 2: 2038-10-11

| Post | Metric | As shown | Read | Source | Log |
|------|--------|----------|------|--------|-----|
| ledger-0007 | Impressions | 412 | exact | typed 2038-10-19 | log:7 |
| ledger-0007 | Reactions | 9 | exact | typed 2038-10-19 | log:8 |
| ledger-0008 | Impressions | 1.234 | as shown | typed 2038-10-19 | log:9 |
| ledger-0008 | Reactions |  | not given | typed 2038-10-19 | log:10 |
| account | Followers | 902 | exact | typed 2038-10-19 | log:11 |

Strongest: no metric is shared by every post (ledger-0008 has no exact impressions). Weakest: ledger-0007 on Reactions (log:8).
```

- The address replaces the ledger key in the Post cell for a post that is `not in the ledger`.
- A `not given` row has an empty As shown cell and is kept: it is what the Gaps section points at.
- The week heading is the Monday of the week; the weeks of the calendar and of this file use the same numbers.

## Recommendations

Each is one action the next calendar can apply, with the log lines it rests on and, when the posts are few, the caution:

```markdown
## Recommendations for next week
1. Put the next "Small tools" post on a Tuesday morning, as a test: the only Tuesday post of week 2 had the most impressions (log:7). It is one post, so run it twice more before changing the rhythm.
2. Ask for a question at the end of the "Database performance" post: it is the only post with comments given (log:12).
```

Not a recommendation: "post more often" (not an action of one slot), "LinkedIn rewards carousels" (a claim about the platform, not a figure of the log), "this is why impressions fell" (a cause the figures cannot show).

## Strategy proposals

```markdown
## Strategy proposals
- Drop the weekly poll pillar. It would stop spending one of three slots on a format with the lowest figure in both weeks (log:8, log:3).
```

The skill proposes; the person changes the strategy with `brand-strategy`.

## Gaps

```markdown
## Gaps
- ledger-0008, Impressions: shown as `1.234`; it can be 1,234 or 1.234. Asked.
- ledger-0008, Reactions: not given.
- Account impressions: not sent this week. Asked.
```
