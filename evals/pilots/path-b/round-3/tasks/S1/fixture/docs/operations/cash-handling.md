# Cash handling

## The float

The till starts every morning with €150: ten 5-euro notes, five 10-euro notes and €50 in coins. Whoever opens counts it and
signs.

## During the day

- Every movement of cash goes through the application, with the method `cash`. Nothing goes on a slip "for later".
- Notes above €50 are not accepted.
- When there is more than €400 in the till, a lead brings the surplus into the safe.

## Cash that belongs to customers

The insurance for the till does not cover the money of other people. **We therefore never hold more than €50 in cash for one
customer at a time**, whatever it is for. Exactly €50 is allowed. Whoever would have to leave more uses a card. If the person
has no card, a friend's card will do; if there is none, there is no way, and we say so in a friendly way before the gear is on
the counter.

The rule is for money we hold and give back. A customer may pay a fee of any amount in cash.

## In the evening

1. Run `python3 -m hall till --day` with the date of the day.
2. Count the till, take off the float of €150.
3. The two numbers are equal. If they differ by more than €5, write it in the diary with your initials.
4. Put the float into the drawer and the rest into the safe.

Do not search for a difference at night. Caspar goes through the lines in the morning, and nine times out of ten it is a card
payment that was typed in as cash.
