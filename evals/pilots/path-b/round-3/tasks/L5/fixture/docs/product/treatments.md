# Treatments

## What we keep

Hive, medicine, first and last day, amount, reason. The medicines and their withdrawal periods are in `config/products.json`. We take the periods from the leaflets of the makers. A medicine that is not in the list is not guessed; we add it when somebody sends us the leaflet.

## The withdrawal period

After a treatment honey may not be taken for some days.

- **The day after the last day of the treatment is day 1 of the period.** Honey may be taken on the day after the last day of the period.
- While the treatment is running, honey may not be taken either.
- With a period of 0 days, honey may be taken on the day after the last day of the treatment.
- If there were several treatments, the one that ends last counts.

Example: the plates of Thymella come out on 30 June. The period has 14 days: 1 July is day 1, 14 July is day 14. Honey may be taken from 15 July on.

| Medicine | Period | Out on 30 June: honey from |
|---|---|---|
| Thymella plates | 14 days | 15 July |
| Acivap 60 | 7 days | 8 July |
| Oxadrop | 0 days | 1 July |
| Strip-A | 21 days | 22 July |

The program refuses a harvest before that day and says from which day on it is possible. `honey_from` is this day everywhere: in the answer of `treat`, with the hive, in the reminders.

The register of medicines has a column "Withdrawal until". That is another day: the last day of the period, 14 July in the example (`register.md`).

## Honey that was taken too early

It is not for people: not to sell, not to give away, not to eat. The keeper marks it, keeps it apart, and asks the vet or the inspector. The bees may have it back. We say this whenever the question comes up, and we do not soften it.

## Why we refuse and do not only warn

A warning is clicked away, with gloves on. Honey with thymol in it is a pity; honey with amitraz in it is a problem for somebody else.
