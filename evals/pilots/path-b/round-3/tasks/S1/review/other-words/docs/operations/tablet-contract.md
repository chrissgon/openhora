# What the tablet expects

The tablet at the desk shows buttons and forms. For each action it starts one command of the application, reads what comes
back and shows it. This page is the agreement between the two sides. Perrin Aldous looks after the tablet.

## Calls

- `python3 -m hall COMMAND --option value ...`, one process for each action.
- Exit code 0: done and saved. Exit code 2: refused by a rule, nothing saved.
- Everything except receipts, mails and exports is one JSON object on one line.
- Amounts are whole cents, in fields that end in `_cents`. Days are `2026-09-18`, moments are `2026-09-18T18:30`.

## Fields the tablet reads

| Command | Fields |
|---|---|
| `quote` | `fee_cents`, `voucher_cents`, `deposit_cents`, `items`, `days` |
| `rent`, `rental-show` | the same, and `id`, `status`, `start` |
| `handover` | `status`, `out_at` |
| `return` | `status`, `late_days`, `late_fee_cents`, `deposit_kept_cents`, `deposit_returned_cents`, `due_cents` |
| `rental-cancel` | `status`, `refund_cents` |
| `course-book` | `id`, `price_cents` |
| `course-cancel` | `refund_cents` |
| `refund` | `refund_cents`, `approved_by`, `left_cents` |
| `till` | `till_cents`, `cash_in_cents`, `cash_out_cents` |
| `overdue` | `overdue` with `rental`, `member`, `late_days`, `items` |

## Options of the deposit, since 2.7

- `handover --deposit-method card|cash`: how the deposit is left; `card` without the option. Cash above the limit is refused.
- `return --condition ITEM=ok|damaged|lost|reported`: once for each item that is not `ok`.
- `return --approved-by BADGE`: the shift lead, as with `refund`. Without it the answer can be `approval_needed`.

`deposit_cents` is what the customer leaves at the handover, 0 when there is nothing to leave. `late_fee_cents` is still the whole late
fee. `deposit_kept_cents` holds everything that was taken out of the deposit, the late fee as well, and `due_cents` is what has to be
paid at the desk on top.

## Errors

`{"error": "approval_needed", "message": "..."}`. The tablet shows the message. It knows these codes: `approval_needed` opens
the field for the badge, `course_full` offers the waiting list, `waiver_missing` opens the waiver. With all other codes it only
shows the message.

## Changes

- A field keeps its name and its meaning for ever. A new need gets a new field.
- New options have a default, so that a tablet that does not know them yet gets the old behaviour.
- Perrin reads the release note, so every new field and option stands there.
