## 2026-12-26: a plain line answers only a shown question, and a list keeps its quick answer (runtime 1470 and 1474)

**Issue 1470.** On the page, the terminal and the MCP mode, a plain line answers a question only when all of these hold:

1. it is the open question of the conversation's last request;
2. the router really asked something ("did not say how to do request N" takes no plain answer: it offers cancel, a flow or `/new`);
3. the conversation shows the question;
4. it was shown before the line was written, whether the line was queued or not.

Otherwise the line is a new request and the older question stays open on its card, whose answer names it. A messaging app is not changed: there the question is bound to the person it was asked of.

**Rejected:** any open question of the last request takes the line. A wrong guess of "answer" can change the older request, and even cancel it when the router then gives a quick answer; a wrong guess of "new" costs one run of the router and leaves the question open.

**Accepted loss:** when a later line became a request after a question was shown, a plain line no longer answers the older question; the person uses its card. A question that only a card or an operation produced is not in the conversation and takes no plain line either.

**Issue 1474.** A list in which no item became a work shows the quick answers first, then one line for each item that was neither answered nor asked about, then the router's question (the questions alone, numbered over the list, the request open) or, when nothing asked, the unrecognised route as before. No new sentence: the fixed ones already exist in both languages. The answers are kept in the question's payload, not in its body, which a phone's card reads questions out of.

**Rejected:** routing only the unanswered item again, and hiding a repeated quick answer: more state for a small gain.
