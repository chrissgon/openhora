# The interface, version 1

For the neighbourhood platform, and for anybody else with whom we agree on it. The interface takes and gives JSON. The address is `https://api.hollowmere-tools.example`.

| Page | About |
|---|---|
| `policy.md` | the rules as numbers |
| `tools.md` | the tools |
| `members.md` | a member: what is open, whether borrowing is possible |
| `loans.md` | borrowing, renewing, bringing back |
| `reservations.md` | waiting for a tool |
| `errors.md` | the codes when something does not work |

## Habits

- Amounts are whole cents, the names end in `_cents`.
- Days are text like `2026-11-17`.
- A field that has no value at the moment is `null`. It is not left out.
- A member is a number. The interface never gives a name.

## How version 1 may change

We have promised the platform that version 1 stays usable (`docs/legal/platform-agreement.md`). So:

1. **A field is never removed and never renamed, and it keeps its meaning.** We may add fields.
2. **When a rule ends, its field stays.** In `/v1/policy` it is `null` from then on. An amount on a loan or a member that can no longer grow is what it is, and 0 when there is nothing. The page of the field says since when the rule has ended.
3. **A code is never given a second meaning.** A code that we no longer send moves to the list "No longer sent" in `errors.md`, with the date. New codes are added to the table above that list.
4. Each change is in the list below, with the day from which it is valid.

## Changes

| Valid from | What |
|---|---|
| 1 March 2027 | A pause instead of the late fee for our own tools. New: `paused_until` on a member, `pause_days` on a loan, `grace_days` and `pause_max_days` in the policy, the codes `paused` and `tool_late`. `late_fee_cents_per_day`, `late_fee_max_cents` and `no_borrowing_over_cents` are `null`. `fees_due` is no longer sent |
| 1 April 2025 | `owner` on a tool; `partner_late_fee_cents_per_day` in the policy |
| 1 June 2024 | `lost_after_days` in the policy |
| 1 October 2023 | version 1 |
