# Members

## `GET /v1/members/{member}`

```json
{
  "member": "M-003",
  "kind": "personal",
  "paid_until": "2027-05-13",
  "loans": ["L-0412"],
  "fees_due_cents": 150,
  "damage_due_cents": 0,
  "can_borrow": true,
  "reason": null
}
```

| Field | Means |
|---|---|
| `member` | the number; the name is not part of the interface |
| `kind` | `personal`, `reduced` or `group` |
| `paid_until` | the last day that the contribution covers |
| `loans` | the open loans |
| `fees_due_cents` | late fees that are not paid: 50 cents per tool and day, and the fee for the machines of a partner |
| `damage_due_cents` | what is open for dirt, missing parts, lost tools and the workshop |
| `can_borrow` | whether this member can borrow today |
| `reason` | the code that borrowing would answer with (`errors.md`), or `null` |

## The reasons

| `reason` | Say it like this |
|---|---|
| `membership_ended` | Your membership has ended. |
| `fees_due` | Please pay your late fees first. |
| `damage_due` | Please pay what is open first. |
| `too_many_tools` | You have three tools at home already. |

If there are several reasons, you get the first one in the order of this table.

Ask again before you show a button. Things change at the desk.
