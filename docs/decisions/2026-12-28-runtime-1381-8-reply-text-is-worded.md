## 2026-12-28: the model words a reply unless the person marked it as their text (runtime-1381-8; part of #1381)

**Decision.** The body of a reply or a reply draft, also one that names its message by number and the answer to the question for its body, is worded by the model, like the body of a new e-mail. It goes on the card as typed only when the line marks it: quotation marks, a colon, or the literal marker ("exact text:"). The colon of a time is no mark. A mark the span took in ("saying: yes") counts. Each address, link and name with "@" goes to the model as a numbered mark, and code puts the exact text back. The person's words stay, with the notice, when a mark is not in the answer exactly once, or when a number written in digits is not in the model's text. The call of a reply adds to the pinned prompt one sentence (ask for, promise and announce nothing the person did not say) and, with marks, one about them. This corrects `2026-11-04-p1-reply-dictated-is-worded.md`, whose say verbs, describing verbs and manner phrases decided which bodies were worded.

**Why.** What a person wrote is read by the model (#1071). The five word lists read it in code, and a body they missed went on the card as the text ("something kind about her work").

**Unchanged.** The compose prompt file and route, the prompt of a new e-mail byte for byte, the checks of the answer, the fallback to the person's words with its notice, and the approval bound to the card's hash.

**What a person sees.** A reply typed with no mark is now worded, a very short one too. When it cannot be worded (no right, a limit, a refused answer, over 1000 characters, a mark or a number lost) the card holds the person's words and the notice says so.

**Changed after the measurement.** A described text with an address was left unworded, and a worded reply asked for something nobody said: the marks and the sentence of a reply answer these. The two sentences are not under the hash that pins the prompt file; they have a pin of their own (`compose_reply_rules` in `scripts/tests/pinned_hashes.json`), so another word of them needs a new measurement.

**Measured** (with a real model, on lines the builder never read). Described replies worded: 20 of 20 (before this change, 15 of 20 went out as typed). Links and addresses exact: 20 of 20. Replies that ask or promise what nobody asked for: 0. Replies that say something the person had not said: 2 of 80, against a bar of 0.

**Approval.** Approved by the maintainer on 2026-12-28, as an exception to the bar it missed (2 of 80 against 0), because the reply is always shown before it goes. The approval covers the two sentences a reply adds to the prompt.

**Known limit.** The person has to read the card: a worded reply can say something they did not.

**Rejected.** A shorter list for the cases the lists got right: it is a list again.

**Limits.** A number the model writes in another form ("5 pm" as "17:00"), or in words outside 2 to 12, keeps the person's words. A lost name or day is not checked by code: the card shows the whole text.
