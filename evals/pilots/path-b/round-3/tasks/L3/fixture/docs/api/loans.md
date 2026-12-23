# Loans

## The loan

Every path here answers with the loan as it is afterwards.

```json
{
  "loan": "L-0412",
  "member": "M-003",
  "tool": "T-001",
  "borrowed_on": "2026-11-03",
  "due_on": "2026-11-17",
  "renewed": false,
  "returned_on": "2026-11-20",
  "days_late": 3,
  "late_fee_cents": 150,
  "charges": [{"kind": "late", "cents": 150, "day": "2026-11-20", "note": ""}]
}
```

| Field | Means |
|---|---|
| `due_on` | the last day on which bringing it back is in time |
| `returned_on` | `null` while the tool is out |
| `days_late` | days after `due_on`: until today while the tool is out, until the day of the return afterwards |
| `late_fee_cents` | the late fee that was charged when the tool came back; 0 while it is out. Our own tools: 50 cents per day, at most 1000 cents. Tools with another `owner`: `partner_late_fee_cents_per_day`, without a maximum |
| `charges` | everything that was charged for this loan. `kind` is `late`, `partner`, `cleaning`, `part` or `lost` |

## `GET /v1/loans/{loan}`

Shows a loan.

## `POST /v1/loans`

Borrows a tool. Body: `{"member": "M-003", "tool": "T-001"}`. Answers with 201, or with 409 and a code from `errors.md`.

## `POST /v1/loans/{loan}/renew`

Renews for 7 days from the due day. Answers with 409 and `renewed_before`, `too_late_to_renew` or `tool_is_reserved` when it is not possible.

## `POST /v1/loans/{loan}/return`

Takes a tool back. Only the desk uses it. Body: `{"dirty": false, "missing_part": false}`; both may be left out. If the tool is late, the fee is charged now and is in the answer.

## What the app should show

- Two days before `due_on`: a reminder. We send one as well.
- When `days_late` is more than 0: how late it is and what that costs. You can work out the fee until today from the numbers of `policy.md`. The amount becomes certain when the tool is back.
