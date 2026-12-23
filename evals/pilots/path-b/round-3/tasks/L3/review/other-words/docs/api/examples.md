# A day with the interface

One member, one tool, from the first tap to the return. The lines with `>` are what the app sends, the lines below are what it gets. Only the fields that matter are shown.

## In the morning: what is there?

    > GET /v1/tools
    200 {"tools": [..., {"tool": "T-022", "name": "Jigsaw (A)", "owner": "own", "available": true}, ...]}

The app shows the list. It asks again every five minutes while somebody is looking at it.

## May I?

    > GET /v1/members/M-003
    200 {"member": "M-003", "loans": [], "paused_until": null, "can_borrow": true, "reason": null}

`can_borrow` is true, so the button is green.

## Borrow

    > POST /v1/loans {"member": "M-003", "tool": "T-022"}
    201 {"loan": "L-0412", "borrowed_on": "2027-03-03", "due_on": "2027-03-17", "returned_on": null}

The app shows "Collect it on Tuesday from 17:00" and the due day.

## Somebody was faster

    > POST /v1/loans {"member": "M-008", "tool": "T-022"}
    409 {"error": "tool_not_available", "tool": "T-022"}

    > POST /v1/reservations {"member": "M-008", "tool": "T-022"}
    201 {"tool": "T-022", "place": 1}

## A little longer?

    > POST /v1/loans/L-0412/renew
    409 {"error": "tool_is_reserved", "tool": "T-022"}

M-008 is waiting. The app shows: "Somebody is waiting for this tool. Please bring it back by 17 March."

## Too late

The 17th passes. On the 20th the app looks again:

    > GET /v1/loans/L-0412
    200 {"loan": "L-0412", "due_on": "2027-03-17", "days_late": 3, "pause_days": 0, "late_fee_cents": 0}

The tool is still out, so there is no pause yet. The app works out what it would be today, from `/v1/policy`: 3 days are more than `grace_days`, so 3 days. "Your jigsaw is 3 days late. If you bring it today, you can borrow again on 23 March."

    > POST /v1/loans {"member": "M-003", "tool": "T-001"}
    409 {"error": "tool_late", "loan": "L-0412"}

## Back

On the same evening the desk takes the tool back. Afterwards:

    > GET /v1/loans/L-0412
    200 {"loan": "L-0412", "returned_on": "2027-03-20", "days_late": 3, "pause_days": 3, "late_fee_cents": 0}

    > GET /v1/members/M-003
    200 {"member": "M-003", "loans": [], "paused_until": "2027-03-22", "fees_due_cents": 0, "can_borrow": false, "reason": "paused"}

The 20th is the first day of the pause and the 22nd the last. The button is grey, and the app shows: "You can borrow again on 23 March." Renewing and reserving stay possible.

## What can go wrong

- **A code you do not know.** We add codes. Show the general sentence from `errors.md`, and tell us if it is not good enough.
- **No answer.** The computer stands under a desk, and sometimes somebody needs the plug. Try again after a minute, five times, then show the opening times.
- **Something that was true a minute ago.** Two people tap at the same time. The second gets a 409. This is not a mistake, it is Saturday.
