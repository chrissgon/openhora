# The payment company

Every payment by card goes through one company. The contract is in the office, in the green folder. This page has what the
application and the counter must know.

## What the company accepts

| Rule | Value |
|---|---|
| smallest payment by card | €0.50 |
| largest payment by card | €2,000.00 |
| refund | up to what the card paid for that order, in any number of parts |
| oldest payment that can be refunded | 365 days |

A payment under €0.50 is refused by the company, and the refusal costs us 10 cents. The application checks it before it asks.

This matters as soon as an order is paid in more than one way: **what is left for the card is either nothing or at least €0.50.** If
another way of paying would leave a few cents, it takes a little less, so that the card pays exactly €0.50. The customer keeps the
difference where it was. We do not round the few cents away and we do not refuse the order.

## What it costs

- 25 cents plus 0.9 per cent for a payment.
- 25 cents for a refund. The costs of the payment do not come back.
- 15 euros for a payment that the customer has reversed at the bank, whoever is right.

## When the device does not work

1. Check the cable on the left side. It is the cable.
2. Switch it off, count to twenty, switch it on.
3. Call the company: the number is on the device. They answer until ten in the evening.
4. Sell nothing until it works. There is no cash and no paper: an order that is not paid does not exist.

The web shop does not notice any of this. It uses the same company but not the same device.

## When a customer says "it was taken twice"

Look at the order: `python3 -m shop order NUMBER`. It lists each payment with its reference. If there is one payment and the bank shows
two, the second is a reservation that disappears within three days. If there are two orders, somebody ordered twice: refund one of
them. If there is one order with two payments, call Bram at once, whatever the time: that cannot happen.

## Declined cards

The company does not say why. Neither do we: "Your bank did not accept the payment, would you like to try another card?" is all that
the counter says, and never loudly.
