## 2026-12-29: the plan says its money, its model and what "Language" means (S5)

**Decision.** With no key for a model, the amount of a task on the plan is the task's own `max_cost_usd`: it holds whatever the model. The plan says the model each task would take now and which tasks are not proven on this machine, or that no key was found; the list is in the payload as `models`, outside the hash, because `auto` chooses when the task runs. The language line says that it is the language of the documents, and in a plan that writes posts that each post keeps the language of its calendar row (payload `posts`).

**Why.** Found in a real run of the weekly flow: a plan made with no key showed none of the flow's four amounts, only a large job of code named its model, and "Language" was read as the language of the posts.

**Rejected.** Putting the model in the hash: it would be a promise `auto` does not make. Stopping the plan when a model cannot be said: the line is information, and the run says why it cannot start.
