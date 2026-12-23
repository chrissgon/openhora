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
  "late_fee_cents_per_day": 50,
  "late_fee_max_cents": 1000,
  "no_borrowing_over_cents": 500,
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
| `late_fee_cents_per_day` | the fee for one of our tools per day |
| `late_fee_max_cents` | the most it can be for one tool |
| `no_borrowing_over_cents` | a member with more late fees than this cannot borrow |
| `lost_after_days` | after so many days late a tool is treated as lost |
| `cleaning_cents` | what it costs when we have to clean a tool |
| `partner_late_fee_cents_per_day` | the fee for a machine whose `owner` is not `own`; it has no maximum |
| `bench_overstay_cents`, `bench_overstay_per_minutes` | the workshop: this amount for every started so many minutes |
