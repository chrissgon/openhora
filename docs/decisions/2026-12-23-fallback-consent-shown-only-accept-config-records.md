## 2026-12-23: only accept-config records what the person was shown (fallback-consent-shown; Refs #1071)

Found by the first review of the conversation specification and reproduced offline on `f59f7268`.

- **The gap.** A line may go to a fallback company only while `config:fallbacks` holds it. `_record_acceptance` wrote that record from the routes the checkout names, and an agent's change (`set_mode`, `set_model`, `give_consent`) called it too. None of them names a company. So after a dated entry named a new company, any such change recorded it as shown. It was latent: the newest entry of `runtime/interpreter_enable.json` names no fallback.
- **Decision.** `config:fallbacks` and `config:accounts` are written by `accept_config` alone (the keyword `shown` of `_record_acceptance`, false by default).
- **`config:accounts` too.** Some of its items are decided by the checkout: a stock source's terms and a media consent word's terms version. A probe showed an agent's change under newer terms of a word removing the item from the list.
- **`config:effective` stays.** It holds the file's own entries; defaults and implied groups are applied when it is read, on both sides of the comparison, so a rewrite under a newer checkout changes nothing.
- **Old records.** `config:fallbacks` and `config:accounts` are now version 2 and a version 1 record holds nothing, because it cannot say who wrote it. So the first acceptance after this change lists every company in force again, for every place that holds the group, and every account item. `config:accounts` needs it because the gap was reachable: `36419faa` (2026-12-16) made a keyless default source serve sounds, so any agent's change after that update recorded the new sound terms as accepted. No migration: there are no users with old data.
- **The hash binds the company.** The `--widen` hash covered only `<place>:interpret-fallback`, so a hash read before the company changed accepted the new one, unseen. A line of that group is now hashed with its `means`, the text the terminal prints (found by the review of this pull request).
- **Not changed.** A group added to a channel's default or to an implied set is listed by no acceptance, with or without an agent's change; that is how `config:effective` was built and is outside this fix.
- **Rejected.** Storing who wrote each record: a version does the same with less.
