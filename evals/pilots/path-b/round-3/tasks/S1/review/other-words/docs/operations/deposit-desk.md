# The deposit at the desk

Keep this next to the tablet. The whole rule is in [The deposit on rented gear](../product/gear-deposit.md).

| Gear | We hold |
|---|---|
| shoes, children's shoes, chalk bag, belay device, helmet | €15 |
| harness, quickdraws, via ferrata set | €30 |
| rope, crash pad | €70 |
| children's harness, children's helmet | nothing |

One rental: €150 at most. Annual pass: half of the sum. Gear of a course: nothing. Booked before 5 October 2026: nothing.

## Handover

1. Look at the amount on the tablet (`deposit_cents`) and say it. If it is zero, do not mention a deposit.
2. Ask: card or cash? In cash we hold up to €50 for one customer, counting what they have left for other rentals. Above that only a card works, theirs or a
   friend's. Without one the gear stays here. Say so before it is on the counter.
3. Check the waiver.
4. Type the handover, with `--deposit-method cash` for cash. Then give the gear.

## Return

1. Put the gear on the counter and ask: "Did anything happen with it?"
2. Look at every piece and choose its word.

   | Word | When | What we keep |
   |---|---|---|
   | `ok` | whole, or normal wear | nothing |
   | `reported` | the customer told us before we found it | nothing, and we say thank you |
   | `damaged` | broken, and nobody said anything | 35 % of the deposit of that piece |
   | `lost` | it is not there; one shoe counts as the pair | the whole deposit of that piece |

3. Type the return, with `--condition` for every piece that is not `ok`.
4. If we keep more than €40 for damage and loss together, the tablet asks for the badge of a shift lead. Exactly €40 needs nobody. A late fee never does.
5. The application takes the late fee first, then damage and loss. It stops when the deposit is used up.
6. Tell the customer the three amounts: what we keep, what goes back, what is still to pay. Only a late fee can be left to pay.
7. Give cash back into the hand. A card is released today; the bank needs up to 5 working days to show it.
8. Damaged and reported gear goes into the red box with a slip.

## When somebody does not agree

They have 14 days after the return to object, by mail to desk@sallowcrag.example or here. Runa answers. Until then the piece stays in the red box.
