# Entry and passes

The prices are the table `data/entry-prices.csv`, the code is `hall/passes.py`. The money for the entry goes through the turnstile and its
own account. It is not in the ledger of the application.

| | Child, until 13 | Youth, 14 to 17 | Adult | Senior, from 65 |
|---|---|---|---|---|
| Single entry | €7 | €9 | €12 | €10 |
| Ten entries | €60 | €78 | €105 | €87 |
| Month pass | none | €39 | €52 | €44 |
| Annual pass | €240 | €348 | €468 | €396 |

What counts is the age on the day of buying.

## Ten entries

A card is valid for two years. Buying another one adds ten entries and starts the two years again. Several people can use one card on the same
day; the desk takes off one entry for each.

A card does not change the kind of a member. Its holders are guests at the gear desk.

## Month pass

It ends on the day before the same date of the next month: bought on 14 March, valid until 13 April. Buying again while it is valid adds a month
at the end, so nobody loses a day.

There is none for children, because they come with an adult and seldom more than twice a week.

## Annual pass

365 days. The holder is an annual member with everything that belongs to it (decision 0009).

It can rest once in its year, for 14 to 90 days. The pass gets longer by the same number of days. We do not ask for a doctor's letter. While it
rests, the holder is still an annual member, but pays the entry like a guest.

## When a pass ends

Every morning the application turns members whose pass has ended into guests. Rentals that are booked already keep their amounts.

There is no automatic renewal. The desk may mention that a pass ends soon, once, in passing.
