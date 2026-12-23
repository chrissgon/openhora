# Loans

## The loan

Every path here answers with the loan as it is afterwards.

```json
{
  "loan": "L-0412",
  "member": "M-003",
  "tool": "T-001",
  "borrowed_on": "2027-03-04",
  "due_on": "2027-03-18",
  "renewed": false,
  "returned_on": "2027-03-21",
  "days_late": 3,
  "pause_days": 3,
  "late_fee_cents": 0,
  "charges": []
}
```

| Field | Means |
|---|---|
| `due_on` | the last day on which bringing it back is in time |
| `returned_on` | `null` while the tool is out |
| `days_late` | days after `due_on`: until today while the tool is out, until the day of the return afterwards |
| `pause_days` | how many days the pause of this loan has; it begins on `returned_on`. 0 when there is none: while the tool is out, up to `grace_days` late, for a group, for a tool with another `owner`, for a lost tool |
| `late_fee_cents` | the late fee that was charged when the tool came back; 0 while it is out. Tools with another `owner`: `partner_late_fee_cents_per_day`, without a maximum. For our own tools the rule ended on 28 February 2027: it is 0, except for loans that came back before that |
| `charges` | everything that was charged for this loan. `kind` is `late` (only before 1 March 2027), `partner`, `cleaning`, `part` or `lost` |

## `GET /v1/loans/{loan}`

Shows a loan.

## `POST /v1/loans`

Borrows a tool. Body: `{"member": "M-003", "tool": "T-001"}`. Answers with 201, or with 409 and a code from `errors.md`.

## `POST /v1/loans/{loan}/renew`

Renews for 7 days from the due day. Answers with 409 and `renewed_before`, `too_late_to_renew` or `tool_is_reserved` when it is not possible.

## `POST /v1/loans/{loan}/return`

Takes a tool back. Only the desk uses it. Body: `{"dirty": false, "missing_part": false}`; both may be left out. If the tool is late, the pause begins now and `pause_days` is in the answer. For a tool with another `owner` the fee is charged.

## What the app should show

- Two days before `due_on`: a reminder. We send one as well.
- When `days_late` is more than 0: how late it is and what follows. You can work out the pause until today from `grace_days` and `pause_max_days` in `policy.md`. It becomes certain when the tool is back.
