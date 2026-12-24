## 2026-12-23: a confirm is bound to what was shown (API-B7)

**The decision.** The nine operations that send words, spend money or download after a preview do it only with the sha256 of that preview: `video-media-find`, `video-media-websearch`, `video-media-scan-explain`, `video-media-fetch-picks`, `video-direct`, `audio-find`, `audio-fetch`, `audio-starter` and `reference-video`. The hash covers the values the press sends, never the sentences. When one of them changed, the press answers `stale` with the new preview and nothing is done. Principle 11: the limit is in code, not in the page showing the right words.

**The maintainer's decision of 2026-12-23: the director in the terminal.** `video-direct` shows the price and what is sent first, and a second command with `--hash` confirms it. It replaces STOP-6 of VQ-P8e (2026-12-14: "no confirm step") for the terminal. On the page it stays one press, bound to what the review shows; the consent of STOP-6 stays. The old entry is not edited.

**Also.** A preview of a paid run says the most it can cost. A model whose runner does not stop at that amount (its adapter's manifest does not say `stops_at_cost`) gets one more sentence: only the time limit stops it. One search or download of a video, and one of a project's sounds, runs at a time in the service. `video-media-set` reads the stored set back, so that a page opened again does not search again.

**Which adapters stop at the amount (hard-limit review, 2026-12-23).** `claude-code` says it: from its code, `run-prompt.sh` gives `--max-cost-usd` to the tool as `--max-budget-usd`, the tool's own spend limit; no paid run measured how far past the amount its last call can go. `api` no longer says it: from its code, `run_agent.py` only refuses a run whose estimated input already passes the amount, and nothing stops a call that is running.

**One press, one start.** For the web search, the explanation and the director, a limit of the account met after the model was started ends the step, and a paused account is refused with nothing sent (`lab.run_skill(one_start=True)`): the lab's wait and new start would spend the amount again, hours later, without a new press. The pause stays for every other run. Nothing under `evals/` changed.

**A confirm is good for one run.** The hash of those three holds how many runs of the skill the project started, and every hash holds the project.

**Rejected.** A token kept by the service between preview and press: it would not survive a restart and the terminal would not have it. A list of adapter names in the runtime: the runtime names no AI tool, so the adapter's manifest says it.

**Known limits.** A paid step that meets a pause looks at it for up to a few seconds, and when the lab's trial of the account is due it makes that one small trial call first. A second download that fails leaves the set as before a download, with its previews already gone: the pictures are searched again. The one-at-a-time rule is per process: a terminal command at the same moment as the service is not covered by it. For the library search and the downloads this costs no money.
