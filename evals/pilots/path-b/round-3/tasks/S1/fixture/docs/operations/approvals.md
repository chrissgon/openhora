# Approvals

Some decisions about money should not rest on one person at the desk at nine in the evening.

## The rule

A single decision that moves **more than €40** of a customer's money, or gives more than €40 of the hall's money away, needs
a shift lead. Exactly €40 does not.

The shift leads are the people with the role `lead` in `data/staff.csv`: Runa Feld, Caspar Nwosu and Sunniva Tarr. One of
them is always in the hall or on the phone.

## In the application

The desk types the badge of the lead after `--approved-by`. The application checks the badge and writes it into the ledger
line. Without it, the action is refused with the error `approval_needed` and nothing is saved.

A lead may approve their own action. We thought about it; with three leads and one on duty it cannot be any other way.

## What is not a decision

Whatever a rule gives or takes by itself: the fee, the late fee, the refund after a cancellation in time. Here nobody has
to approve anything, whatever the amount.

## Splitting

Two refunds of €30 for the same evening are one refund of €60. Runa looks through the list once a month.
