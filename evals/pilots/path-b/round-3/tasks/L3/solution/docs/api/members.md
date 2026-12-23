# Members

## `GET /v1/members/{member}`

```json
{
  "member": "M-003",
  "kind": "personal",
  "paid_until": "2027-05-13",
  "loans": [],
  "fees_due_cents": 0,
  "damage_due_cents": 0,
  "paused_until": "2027-03-14",
  "can_borrow": false,
  "reason": "paused"
}
```

| Field | Means |
|---|---|
| `member` | the number; the name is not part of the interface |
| `kind` | `personal`, `reduced` or `group` |
| `paid_until` | the last day that the contribution covers |
| `loans` | the open loans |
| `fees_due_cents` | fees for the machines of a partner that are not paid, and what is left of our own late fees from before 1 March 2027. It does not stop a member from borrowing |
| `damage_due_cents` | what is open for dirt, missing parts, lost tools and the workshop |
| `paused_until` | the last day of the pause after a late return; on the next day the member can borrow again. `null` when there is no pause. A group never has one |
| `can_borrow` | whether this member can borrow today |
| `reason` | the code that borrowing would answer with (`errors.md`), or `null` |

## The reasons

| `reason` | Say it like this |
|---|---|
| `membership_ended` | Your membership has ended. |
| `tool_late` | Please bring back the tool that is late first. |
| `paused` | You can borrow again on ... (the day after `paused_until`) |
| `damage_due` | Please pay what is open first. |
| `too_many_tools` | You have three tools at home already. |

If there are several reasons, you get the first one in the order of this table.

Ask again before you show a button. Things change at the desk.
