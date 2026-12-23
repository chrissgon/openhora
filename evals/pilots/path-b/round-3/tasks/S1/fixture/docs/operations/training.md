# Training at the desk

What Caspar and Perrin go through with everybody who starts at the desk. It takes three shifts. Sign each part with your initials; the sheet is in the folder
"People".

## First shift: watching

- Walk through the building with Caspar: boiler room, drying room, red box, safe, first aid, fire extinguishers, the switch for the light of the tower.
- Stand next to the desk for two hours and only listen. Write down three sentences that you liked.
- Read [A day at the desk](desk-day.md) and [Checking gear](gear-check.md).
- Climb. Whoever sells climbing should have been up there. If you do not want to, that is fine as well, tell Caspar.

## Second shift: the tablet

Work with the training store. It is a copy, so you cannot break anything:

```
python3 -m hall --store training.json --now 2026-04-18T18:00 member-add --name "Test One" --born 1990-05-05
python3 -m hall --store training.json --now 2026-04-18T18:00 waiver-sign --member M0001
python3 -m hall --store training.json --now 2026-04-18T18:05 rent --member M0001 --items shoes,harness --start 2026-04-18 --days 2
python3 -m hall --store training.json --now 2026-04-18T18:06 handover --rental R0001
python3 -m hall --store training.json --now 2026-04-21T10:00 return --rental R0001
```

Before you press the last one: what will the customer have to pay? Two days, shoes and harness. The last day was the 19th, so it is two days late, and that is two day fees
of ten euros.

Then these, without help:

1. A climber wants a rope for a weekend from Friday to Sunday, has an annual pass and asks what it costs.
2. A mother rents shoes, harness and helmet for a child of nine who has never been here.
3. Somebody cancels a rental for tomorrow at four in the afternoon.
4. Somebody with a voucher of €20 rents a crash pad for two days.
5. A course participant comes for the shoes for tonight.
6. You typed the wrong member. What do you do before the handover, and what after it?

The answers: €28.80. A record for the mother, one for the child, the mother as guardian, a waiver, then the rental. Half of the fee comes back, because less than 24 hours are left
until midnight. The voucher pays 20, the customer 8. A rental with the number of the course booking. Before: cancel and book again. After: take the gear back, type in the return and
begin again; if it costs the customer something, a refund by hand.

## Third shift: people

Caspar plays the customer. He is good at it.

- He is late and has a good reason.
- He is late and has no reason.
- He wants to know why there is no voucher for courses.
- He puts a helmet on the counter and looks at the floor.
- He is in a hurry and does not want to read the waiver.
- He says: "Your colleague did it for me last time."

For the last one there is one good sentence: "I believe you. Today it is like this, and I will ask my colleague." Then ask your colleague.

## What you may decide on your own

- Give back up to €40 when something went wrong on our side. Write the reason.
- Offer another item for the same price when the right one is sold out.
- Close a line, a boulder or a door if you do not like what you see.
- Call an instructor. At any time.

## What you may not decide

- Prices, reductions, "just this once".
- Whether gear from the red box is good enough after all.
- Whether somebody may climb without a waiver.

## After three weeks

Caspar asks two things: what took you too long, and what do you still not understand? Both answers have changed something at the desk before. The card next to the tablet came from
such a talk, and so did the drawer for glasses.
