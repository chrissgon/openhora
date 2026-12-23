# Rules as numbers

`GET /v1/policy`

The app shows these numbers instead of knowing them. When the council changes a rule, the answer changes, and nobody has to build a new app.

```json
{
  "loan_days": 14,
  "renewals": 1,
  "renewal_days": 7,
  "tools_per_member": 3,
  "tools_per_group": 10,
  "grace_days": 2,
  "pause_max_days": 30,
  "late_fee_cents_per_day": null,
  "late_fee_max_cents": null,
  "no_borrowing_over_cents": null,
  "lost_after_days": 60,
  "cleaning_cents": 500,
  "partner_late_fee_cents_per_day": 200,
  "bench_overstay_cents": 50,
  "bench_overstay_per_minutes": 10
}
```

| Field | Means |
|---|---|
| `loan_days` | how long a loan lasts |
| `renewals`, `renewal_days` | how often a loan can be renewed, and for how long |
| `tools_per_member`, `tools_per_group` | how many tools at a time |
| `grace_days` | one of our tools that comes back up to so many days late has no consequence |
| `pause_max_days` | if it is later, the member cannot borrow for as many days as it was late, at most so many. Not for groups |
| `late_fee_cents_per_day` | `null`: since 1 March 2027 there is no fee for our own tools |
| `late_fee_max_cents` | `null` since 1 March 2027 |
| `no_borrowing_over_cents` | `null`: since 1 March 2027 open fees do not stop a member from borrowing |
| `lost_after_days` | after so many days late a tool is treated as lost |
| `cleaning_cents` | what it costs when we have to clean a tool |
| `partner_late_fee_cents_per_day` | the fee for a machine whose `owner` is not `own`; it has no maximum |
| `bench_overstay_cents`, `bench_overstay_per_minutes` | the workshop: this amount for every started so many minutes |
