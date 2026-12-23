# Gear rental

What it costs to rent gear, and the steps from the booking to the return. The code is in `hall/pricing.py`,
`hall/stock.py`, `hall/deposits.py` and `hall/rentals.py`.

## Who can rent

Everybody with a record as a guest or a member, see [Members](members.md). Below 18 years an adult has to stand on the
record as guardian. Gear leaves the desk only when the climber has signed a waiver within the last year.

A rental is for one climber. It holds each item at most once. Two climbers are two rentals.

## The fee

The day fee of every item is in `data/gear-catalogue.csv`.

- A rental lasts from 1 to 14 days.
- The first three days cost the full day fee. From the fourth day on, a day costs half.
- Annual members pay 20 % less on the result.
- A voucher takes its value off what is left. See [Vouchers](vouchers.md).
- Gear that belongs to a course costs nothing for the evenings of the course. See [Courses](courses.md).

Example: shoes and a harness for five days cost (€5.00 + €5.00) x 3 + (€5.00 + €5.00) x 2 x 50 % = €40.00, for an
annual member €32.00.

The fee is paid when the rental is booked, by card, in cash or with a voucher.

## Handover

The gear can be picked up from the first day on, at any time while the hall is open. Who comes later than the first day
still brings it back on the last day that was booked.

For everything booked since 5 October 2026 the desk also holds a deposit at this moment: €15, €30 or €70 for each item, at most €150
for the rental. Who leaves how much, and what happens with it at the return, stands in [The deposit on rented gear](gear-deposit.md).

## Return

Gear is back in time when it is at the desk on the last day before the hall closes. The closing times are in
[Seasons](seasons.md).

For each day after that, the customer pays one day fee of every item, without the reduction for later days or for members.
After 14 late days nothing is added any more; the desk then phones.

The late fee is taken out of the deposit first. Whatever the deposit does not cover is paid at the desk.

## Cancelling

A rental can be cancelled until it is handed over.

- 24 hours or more before the first day begins (at midnight), the whole fee comes back.
- After that, half of it comes back.
- The part that a voucher paid goes back on the voucher.
- A deposit does not have to be given back, because it is only held at the handover.

## When nothing is free

The application counts the pieces for every day of a rental. A piece that is late counts as taken until it is back. The
desk offers another day or another item; it does not promise a piece that is still out.
