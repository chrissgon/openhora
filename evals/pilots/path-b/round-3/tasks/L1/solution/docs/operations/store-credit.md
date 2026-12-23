# Store credit: counter and office

The rules are in `docs/product/store-credit.md`. This page is how we work with them.

## At the counter

**A trade-in.** Type the valuation from the form, without the bonus. The application adds the 10 per cent:

    python3 -m shop credit add C0001 24.75 --reason trade-in --by sofie

**Goodwill.** A clerk gives up to €20 at a time, a manager up to €50. Write a short reason; it stays in the shop. Do not tell customers these amounts.

    python3 -m shop credit add C0001 10 --reason goodwill --by sofie --note "present came too late"

**What does the customer have?** `credit show C0001` lists each amount with its last day, the first to end on top.

**Paying.** The till asks "Use store credit?". Yes is `checkout ... --credit`.

**Bringing back.** `refund ... --to-credit` when the customer wants credit. From day 31 until day 60 this is the only way, and a manager must do it.

## When the application says no

| Code | Say | Do |
|---|---|---|
| `credit_limit` | "This one by bank transfer, or shall we wait until you have used something?" | a customer has at most €250 |
| `not_allowed` | "One moment, I ask my colleague." | the amount or the act is for a manager |
| `customer_blocked` | what you say at any block | nothing is given |
| `return_window_closed` | until day 60: "We can give you store credit for it." | call a manager |

## At night

`credit expire` runs at **03:00**, after the backup and before the exports. It writes off what has ended. It may run twice. Customers cannot use ended credit even if the job was missed: the job is for the books.

## In the office

- `export credit --from DAY --to DAY --out FILE` runs with the other exports at 03:10. The form is in `docs/operations/bookkeeping.md`. The total of all files since the first day is what we owe our customers.
- The payments export stays cards only.
- The day report has `credit_cents`: what credit paid that day minus what went back to it. The difference must still be zero.
- A mistake is corrected with a new movement, never in the table.
