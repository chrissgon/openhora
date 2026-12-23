# Tests

    python3 -m unittest discover -s tests -t .

Half a second. There is no reason not to run them.

## How they are made

`tests/helper.py` has a small library: six tools (two belong to the Ring), a person, a person with a reduced contribution, a group, and somebody whose contribution has ended. `self.day("2026-11-18")` moves the day, `self.lend()` lends, `self.back(loan, day)` brings back, `self.refused(code, call, ...)` expects a no.

## What a good test does here

- **It stands on both sides of an edge**: the due day and the day after, exactly 5 euros and 5.50, day 59 and day 60. Nearly all mistakes of the last years sat there. Version 4.1 repaired one that was a single day.
- **It uses the example of the council.** If a decision has an example with dates, the test has the same dates. Then somebody from the council can read it.
- It looks at what people see: the message, the receipt, the answer to the platform. A right number in the file does not help a member who gets a wrong letter.
- It asks about groups and about the machines of the Ring separately. A rule for persons and our own tools is not automatically a rule for them.

## When a rule changes

The old tests of the rule go, new ones come. Do not make the old ones "a bit" different: read them, ask what each wanted to know, and write down what is true now. A test that nobody understands any more is deleted together with its rule.

What must *not* change deserves a test as well.

## An old file

Keep a small state file from the version before in the test, as text, and open it with the new version. It should have an open loan, a closed one, a charge and a payment.
