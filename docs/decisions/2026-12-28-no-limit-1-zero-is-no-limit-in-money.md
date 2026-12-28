## 2026-12-28: a person may take away the limit in money of a model (NO-LIMIT-1)

A task stops at the ceiling of its model: the gate file's for a listed one, 5 dollars or the person's own amount for one they added. The maintainer decided on 2026-12-28 that these defaults stay and that the person may write 0, for no limit, on any model.

**Decision.** `limit_usd` of `other_models` takes the whole number 0. The person writes it with `other-model --limit-usd 0`, reads what it means and accepts the file. A plan with a task on such a model says so, and its hash covers it. What the person approved before the 0 keeps its limit: a run needs the mark in the card that added its task, or in the content of the routine's approval, beside the 0. A routine approved before asks again at its next slot. Only a run started by hand on a model the person names needs neither.

**For a listed model too.** The same command takes the full id of a model of `evals/eval-gate.json` with `--limit-usd 0` and nothing else. It holds for every task that runs on that model, also where `auto` chose it. The gate file does not change, so no test of the lab ever runs without its limit.

**Who can approve such a plan.** Whoever may approve a plan: an AI client the person connected and allowed to approve plans (`approve-plans`), or to accept added tasks (`approve-acceptances`), can approve one with this mark. The project gives it neither by default. Only the person writes the 0 that puts the mark there.

**What it removes.** The stop at an amount, for the tool and for the key proxy. The 5 million tokens of a run with no known price and the 20 million beside a typed price go too: a stop the person did not choose would be a limit under another name.

**What stays.** The time limit, the runs a day, the person's own limit in tokens, the amount a task names, the limits of a paid key, and the person's stop. The key proxy still counts.

**Never by mistake.** Only the whole number 0 in the file and a plain `0` typed are "no limit". An empty value, a missing one, 0.001, `-0`, a number too small to hold and a price nobody knows are refused or keep the limit.

**The account's limit.** A run that met it began again from zero and counted no try, since an amount was there to end it. With no limit that start counts as a try, and the failure says so.

**A consent ends.** An agent or a routine that may go on alone was allowed to with a limit, so writing 0 asks for that again. A routine on a proven model has no consent to end, so its approval covers the 0 too.

**Rejected.** A 0 in a flow file or on a task: the person would not be the one who wrote it. A new column on a stored task: the card that added it already says it. A new option of the key proxy: it takes a very large amount as it is, so no image is built.

**The safety given up.** A run that goes round in circles is stopped by its time and by the person alone. The default does not move, and only the person's own word, read back to them, takes the limit away.
