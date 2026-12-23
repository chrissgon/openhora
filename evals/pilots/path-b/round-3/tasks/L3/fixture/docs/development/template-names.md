# The names in the templates

A template in `templates/` is a text with names like `$due`. `toollib/render.py` fills them in. This is the list, so that whoever writes a text does not have to read Python.

## In every template

| Name | Becomes | From |
|---|---|---|
| `$library`, `$site`, `$email` | our name, address on the web, e-mail | `library` |
| `$loan_days` | 14 | `loans.days` |
| `$renewal_days` | 7 | `loans.renewal_days` |
| `$fee_per_day` | 50 cents | `late.fee_cents_per_day` |
| `$fee_max` | 10 euros | `late.fee_max_cents` |
| `$fee_max_days` | 20, the day on which the maximum is reached | worked out |
| `$fee_block` | 5 euros | `late.no_borrowing_over_cents` |
| `$cleaning` | 5 euros | `charges.cleaning_cents` |
| `$bench_hour`, `$bench_extra`, `$bench_minutes` | 3 euros, 50 cents, 10 | `bench` |

## When it is about a loan

| Name | Becomes |
|---|---|
| `$name` | the name of the member |
| `$tool`, `$tool_id` | Jigsaw (A), T-022 |
| `$loan` | L-0412 |
| `$borrowed`, `$due` | 3 November 2026 |
| `$value` | what the tool is worth |
| `$days_late` | "1 day", "7 days" |
| `$fee_so_far` | the late fee until today |
| `$partner`, `$partner_fee` | only for a machine of a partner: its name and its fee per day |
| `$returned`, `$lines` | only on the receipt of the return |

## Good to know

- Write the text so that it fits every number. "for $renewal_days days" is right for 7 and wrong for 1; we accept that.
- `$fee_per_day` brings its unit along: "50 cents". Do not write "euros" behind it.
- A name that does not exist stops the message. The tests fill in every template once.
- If you need a new name, ask Piet, or add it to `render.py` and here.
