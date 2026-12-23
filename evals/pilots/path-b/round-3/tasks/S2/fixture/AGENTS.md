# Wrenhollow Garden Centre: words and rules

Wrenhollow Garden Centre is a family business at the edge of Ostley: plants, soil, a café in the old glasshouse, workshops. This
repository holds everything we write for customers and the rules behind it. There is no program in it. Texts are copied from here to the
website, the door, the counter and the mail programme by hand.

## Where things are

- `docs/decisions/`: what was decided and why, numbered. Never edited after the day they were taken.
- `docs/product/`: the pages of the website: opening hours, prices, café, delivery and so on.
- `docs/shop/`: signs and notices that hang in the shop.
- `docs/marketing/`: how we write (`voice.md`, `claims.md`, `names.md`, `channels.md`), the calendar, announcements and posts.
- `docs/support/`: the FAQ, how we answer mail, and the saved answers under `answers/`.
- `docs/operations/`: how the shop runs. Not for customers.
- `docs/leaflets/`: care sheets for the rack next to the tills.
- `docs/notes/`: minutes, drafts, what customers said. A record of a day, never a rule.
- `data/`: price list, visitor counts and open orders, as exported from the tills and the barrier.

## Which file wins

1. `docs/decisions/`; the higher number wins over the lower one, on the points it names.
2. `docs/operations/` and the four rule files in `docs/marketing/` (`voice.md`, `claims.md`, `names.md`, `channels.md`).
3. `docs/product/`, `docs/shop/`, `docs/support/`.
4. `data/` shows what is in the tills today. `docs/notes/` decide nothing.

A page for customers that no longer fits a decision has to be changed.

## Working here

- Everything is Markdown, in English, euros and the 24-hour clock.
- A new number for customers is changed in every place that names it, on the same day.
- Past announcements and posts stay as they were sent.
- There are no tests. Read the pieces next to each other before you hand them over.
