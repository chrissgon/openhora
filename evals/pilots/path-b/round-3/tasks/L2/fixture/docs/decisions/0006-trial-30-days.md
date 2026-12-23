# 0006: The trial lasts 30 days

- **Status:** Accepted
- **Date:** 11 November 2025
- **Decided by:** Hollis Wren
- **Changes:** the 14 days we have had since the start

## Decision

A new choir tries Stavewell for **30 days** without paying and without giving us payment details. During the trial it has everything that the Chamber plan has. At the end the choir picks a plan, or the account is closed and its data deleted after a further 30 days.

## Why

A choir meets once a week. In 14 days a leader gets two rehearsals, and the first one goes on typing names. Bettina read back through 52 trials that ended without a purchase: in 23 of them the leader had written something like "we did not really get to it". Thirty days are four rehearsals, five with luck, and that is enough to see whether attendance has become easier.

It costs us little. A choir on trial takes some storage and about twenty minutes of Bettina's time.

## What it changes

- `TRIAL_DAYS` in `stavewell/plans.py`, done on 12 November.
- The public pages still say 14 in several places. Yusra will put them right with the next larger change to the site.
- The two mails during the trial go out on day 3 and day 24 instead of day 2 and day 11.

## What we looked at and left

- **Asking for a card at the start.** More people would end up paying. A part of them would do so by accident, and they would be right to be angry.
- **60 days.** Leaders put it off. A limit that is too kind is not a help.
