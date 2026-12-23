# Store credit at the counter and in the office

The rule is in `docs/product/store-credit.md`. Here is what we do.

## Giving it

| For | Command | Who |
|---|---|---|
| used games | `python3 -m shop credit add C0001 24.75 --reason trade-in --by sofie` | clerk, manager |
| a gesture | `python3 -m shop credit add C0001 15 --reason goodwill --by sofie --note "late parcel"` | clerk up to €20, manager up to €50 |

For used games type the valuation from the form and nothing else. The 10 per cent come on top by themselves. Say the last day aloud; it is in the answer.
The note is for us and leaves the shop in no file. What we may give as a gesture is not told to customers.

`python3 -m shop credit show C0001` answers "how much" and "until when".

## Paying and bringing back

Ask "Shall we use your store credit?" With a yes the till adds `--credit`. A ticket always needs the card.

If something comes back, the application divides the money. Add `--to-credit` when the customer wants credit. From day 31 to day 60 this is the only way, and
a manager has to look at the game and do it.

## The application says no

| Code | What to do |
|---|---|
| `over_credit_limit` | more than €250 together. Offer the bank transfer, or a smaller amount another day. We do not split one form. |
| `too_much_goodwill` | a clerk asks a manager. Over €50 it is a complaint for Runa. |
| `not_allowed` | volunteers fetch a clerk; for a late return, a manager |
| `customer_blocked` | no gifts and no trade-in. Fetch a manager. Refunds do work. |
| `return_window_closed` | day 31 to 60: a manager, with `--to-credit`. Later: a friendly no. |
| `account_has_open_matters` | the customer spends the credit first, or gives it up in writing |

## The night

At 03:00 the office computer runs `python3 -m shop credit expire`. It writes off what ended the day before. It comes after the backup and before the exports of
03:10, and it may run twice. A night that was missed does no harm to a customer: ended credit no longer counts anyway.

## The books

`python3 -m shop export credit --from DAY --to DAY --out FILE` runs with the other exports. Its form is in `bookkeeping.md`.
