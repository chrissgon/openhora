# Gear deposit

We hold a deposit on rented gear and give it back when the gear comes back in time and whole. This page is the whole rule. The code is in
`hall/deposits.py`; the reasons are in the decisions 0012 and 0014.

## From when

For every rental **booked on or after 5 October 2026**, the first day of the autumn season. A rental that was booked before that day has no deposit,
also when the gear is picked up later (decision 0003).

## How much

| Class in the catalogue | Items | Deposit for each item |
|---|---|---|
| small | shoes, children's shoes, chalk bag, belay device, helmet | €15 |
| medium | harness, quickdraws, via ferrata set | €30 |
| large | rope, crash pad | €70 |
| child-safety | children's harness and children's helmet | no deposit |

- The number of days and the fee play no part.
- The deposits of all items are added up. For one rental we hold at most **€150**. This is what our insurance covers.
- **Annual members** leave half. The limit of €150 comes first, the half afterwards, so an annual member never leaves more than €75.
- What counts is the kind of member on the day of the booking.
- Gear that belongs to a course has no deposit: the course price is the whole price.
- A voucher pays fees only. It never lowers or replaces a deposit.

Example: a rope, a crash pad and a harness come to €70 + €70 + €30 = €170. We hold €150, for an annual member €75.

## When and how it is held

The amount is in the quote and in the mail after the booking. It is held at the handover, not at the booking, so a rental that is cancelled never had
a deposit.

It is held on the card or taken in cash. In cash we hold at most **€50** for one customer at a time, all rentals together. Anything above that needs a
card.

## What we may keep

1. **Late return.** The late fee is taken out of the deposit first. If the deposit is not enough, the customer pays the rest at the desk.
2. **Damage.** For a damaged item we keep 35 % of the deposit of that item. Normal wear is not damage.
3. **Loss.** For a lost item we keep the whole deposit of that item.

The deposit of an item is the amount from the table, for annual members half of it. Shares are rounded down to 5 cents (decision 0004).

We go through the three in this order until the deposit is used up. For damage or loss we **never** ask for more than the deposit, whatever the item is
worth.

**Reported gear costs nothing.** Whoever tells us about a hard fall, a drop or damage before we find it pays nothing for it, even if the gear has to be thrown
away (decision 0005). A late fee is still due.

Example: a guest brings back a rope and shoes two days late, and the rope has a cut that nobody mentioned. We hold €85. The late fee is 2 x €17 = €34, the cut costs
35 % of €70 = €24.50. We keep €58.50 and give €26.50 back.

## Who decides

If we keep more than **€40** for damage and loss at one return, a shift lead approves it. The late fee needs no approval.

## Giving it back

What is left goes back at the return: cash into the hand, a hold on a card is released on the same day. The bank needs up to **5 working days** to show it.

A customer who does not agree can object within **14 days** after the return, in person or by mail to desk@sallowcrag.example. Runa answers. Until then we keep the
item.

## In the books

A deposit is not income while we hold it. It stands below the total of a receipt, never in it, and it is not in the month report. What we keep is income on the day we keep
it. The bookkeeper gets a file of its own, `python3 -m hall export-deposits`.
