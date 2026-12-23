# Loans

## The loan

Every path here answers with the loan as it is afterwards.

```json
{
  "loan": "L-0412",
  "member": "M-003",
  "tool": "T-001",
  "borrowed_on": "2027-02-19",
  "due_on": "2027-03-05",
  "renewed": false,
  "returned_on": "2027-03-10",
  "days_late": 5,
  "late_fee_cents": 0,
  "pause_days": 5,
  "charges": []
}
```

| Field | Means |
|---|---|
| `due_on` | the last day on which bringing it back is in time |
| `returned_on` | `null` while the tool is out |
| `days_late` | days after `due_on`: until today while the tool is out, until the day of the return afterwards |
| `late_fee_cents` | the late fee that was charged when the tool came back; 0 while it is out. Our own tools: 0 since 1 March 2027; a loan that came back before has the fee of that time. Tools with another `owner`: `partner_late_fee_cents_per_day`, without a maximum |
| `pause_days` | for how many days the member cannot borrow because of this loan. The day of the return is the first of them. 0 while the tool is out, up to `grace_days` late, for a tool with another `owner`, and for a group; `pause_max_days` at most |
| `charges` | everything that was charged for this loan. `kind` is `partner`, `cleaning`, `part` or `lost`; `late` only on loans that came back before 1 March 2027 |

## `GET /v1/loans/{loan}`

Shows a loan.

## `POST /v1/loans`

Borrows a tool. Body: `{"member": "M-003", "tool": "T-001"}`. Answers with 201, or with 409 and a code from `errors.md`.

## `POST /v1/loans/{loan}/renew`

Renews for 7 days from the due day. Answers with 409 and `renewed_before`, `too_late_to_renew` or `tool_is_reserved` when it is not possible.

## `POST /v1/loans/{loan}/return`

Takes a tool back. Only the desk uses it. Body: `{"dirty": false, "missing_part": false}`; both may be left out. If the tool is late, the pause or the fee of the partner begins now and is in the answer: `pause_days`, `late_fee_cents`.

## What the app should show

- Two days before `due_on`: a reminder. We send one as well.
- When `days_late` is more than 0: how late it is and what follows. For one of our tools: nothing up to `grace_days`, after that a pause of `days_late` days, at most `pause_max_days`. For the machine of a partner: the fee per day from `policy.md`. It becomes certain when the tool is back.
