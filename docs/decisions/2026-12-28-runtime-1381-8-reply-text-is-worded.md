## 2026-12-28: the model words a reply unless the person marked it as their text (runtime-1381-8; part of #1381)

**Decision.** The body of a reply or a reply draft that the interpreter decided is worded by the model, like the body of a new e-mail. It goes on the card as typed only when the line marks it: quotation marks, a colon, or the literal marker ("exact text:"). The colon of a time is no mark. This corrects `2026-11-04-p1-reply-dictated-is-worded.md`, whose say verbs, describing verbs and manner phrases decided which bodies were worded.

**Why.** What a person wrote is read by the model (#1071). The five word lists read it in code, and a body they missed went on the card as the text ("something kind about her work").

**Unchanged.** The compose prompt and route, what the model is sent, the checks of its answer, the fallback to the person's words with its notice, and the approval bound to the card's hash.

**What a person sees.** A reply typed with no mark is now worded, a very short one too. When it cannot be worded (no right, a limit, a refused answer, over 1000 characters) the card holds the person's words and the notice says so.

**Rejected.** A shorter list for the cases the lists got right: it is a list again.

**Not covered.** A reply that the closed forms read by its message number, and the answer to "what should the reply say?", keep the words as typed, as before: neither passes the two seeds this changes.
