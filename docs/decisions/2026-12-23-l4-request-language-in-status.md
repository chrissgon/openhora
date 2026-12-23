## 2026-12-23: `status` says the language a request was asked in (L4, the runtime's half of #901)

**The decision.** Each request of `status` carries `language` beside `model`, in the same shape: the tag the person chose, or null when they chose none (a request a routine makes has the routine's own, which the fire writes on its row). The key is always there, as `model` is. `task` needed no change: it gives the store's row, which holds both.

**What it is not.** It is the request row's own choice. The project's `language` is not shown in its place, because a request that follows the project follows it at each run, also after the setting changes. The router's proposal is not shown either: the person sees it on the plan and approves it there.

**The terminal.** It prints the answer of the operation as JSON, so the key is what a person reads. The help of `status` now names `model` and `language`. The issue's `Language: en` in `status` is therefore the key `language` with the value `en`, and "shows nothing" is null. The runtime's sentences to a person are unchanged.

**Rejected.** Leaving the key out when no language was chosen: `model` does not do that, and a page would have two rules for two neighbours.

**Open in #901.** The words on the page's request line (`Language: <tag>`), which come with the interface's own work.
