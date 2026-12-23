# The names in the templates

A template in `templates/` is a text with names like `$due`. `toollib/render.py` fills them in. This is the list, so that whoever writes a text does not have to read Python.

## In every template

| Name | Becomes | From |
|---|---|---|
| `$library`, `$site`, `$email` | our name, address on the web, e-mail | `library` |
| `$loan_days` | 14 | `loans.days` |
| `$renewal_days` | 7 | `loans.renewal_days` |
| `$grace_days` | 2 | `late.grace_days` |
| `$pause_from` | 3, the first day late that leads to a pause | worked out |
| `$pause_max` | 30 | `late.pause_max_days` |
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
| `$grace_until` | the last day on which the tool can come back without a consequence, as a date |
| `$pause_days`, `$borrow_again` | only when there is a pause, or would be one if the tool came back today: its length, and the first day on which borrowing works again |
| `$partner`, `$partner_fee`, `$fee_so_far` | only for a machine of a partner: its name, its fee per day, the fee until today |
| `$returned`, `$lines` | only on the receipt of the return |

## Good to know

- Write the text so that it fits every number. "for $renewal_days days" is right for 7 and wrong for 1; we accept that.
- `$partner_fee` brings its unit along: "2 euros". Do not write "euros" behind it.
- A template can have a sister for a machine of a partner (`_partner`) or for a group (`_group`). `render.version` takes it if it is there.
- A name that does not exist stops the message. The tests fill in every template once.
- If you need a new name, ask Piet, or add it to `render.py` and here.
