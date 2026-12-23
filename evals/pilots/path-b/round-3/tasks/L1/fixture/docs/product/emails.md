# E-mails

The application writes two e-mails; the web shop sends them. Both are plain text, short, and signed by a person.

## The order confirmation

Goes out when an order is paid. It says:

- the number of the order;
- every line with its quantity and what it cost after the discount;
- shipping and the total;
- **every way of paying that was used, each with its own amount.** The amounts add up to the total. A customer must be able to
  hold the e-mail beside the statement of their bank and find the same number there;
- when the parcel comes or where to pick up;
- how to bring things back.

## The refund notice

Goes out when a refund is made. It says:

- the number of the order and the amount of the refund;
- **where the money goes, each way with its own amount**, and how long that takes;
- when a part of it has an end date, that date;
- how to reach us.

## The tone

As at the counter: friendly, no exclamation marks, no advertising. An e-mail about money is not the place for a newsletter.
Nobody is ever told in an e-mail that they are blocked; we call.

## What is never in an e-mail

- a card number or a part of one: we do not have it;
- the reason a member of staff wrote down for something;
- the number of the customer: it means nothing to them, and it is what the books use.

## When a text changes

The texts are in `shop/templates/`. A new sentence about money is read by Nadia, everything else by Sofie. The tests check
that no name in a template stays open.
