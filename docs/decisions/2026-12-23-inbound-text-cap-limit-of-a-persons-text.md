## 2026-12-23: a text a person sends has a limit, and a longer one is refused whole (INBOUND-TEXT-CAP, last slice; #1070)

**Decision.** A text a person sends has at most 8,000 characters (the maintainer's decision of 2026-12-23: a restrictive default the project may widen). A longer one is never cut. A fixed sentence says how long it is, what the limit is, that nothing was done and what to do. One module, `runtime/person_text.py`, says whether a text is too long, and every channel asks it before anything reads the words.

**The numbers.**

| Number | Value | Why |
|---|---|---|
| default | 8,000 | the decision |
| lowest | 1,000 | below it a typed command with its hash, a reminder or a short e-mail would not fit |
| highest | 20,000 | the worst line then takes under 4 s to read (below) |
| folded text | 3 times the limit | the readers fold a line (lower case, no accent) and one character may become eighteen (U+FDFA). A Korean syllable becomes two or three, so a bound equal to the limit would refuse plain Korean |

The setting is `text_limit` in `docs/workbench/runtime.json`. Raising it is a widening and is on the list `accept-config` shows; lowering it is not. A line end counts once and the blanks at the two ends do not count.

**The week phrases: 5, not 20.** This changes the number of `2026-12-23-inbound-text-cap-week-phrases-bound.md`. That entry left open that each phrase costs one more reading of the whole line, so a line of 8,000 characters with 20 phrases still took 2.6 s, and up to 4.1 s folded. A person may list the five days of next week in one line, and hardly more. With 5 such a line reads as before, and the sixth phrase gets the question that already exists, "which day next week?".

**Measured** (`natural.understand`, one container, the best of two runs, the worst line found with 5 week phrases):

| Limit | Worst line | Before (20 phrases) |
|---|---|---|
| 8,000 | 1.4 s | 2.6 s plain, 4.1 s folded, 20 s with U+FDFA (no folded bound) |
| 20,000 | 3.7 s | not run |

About twenty other readers of a line were measured at 8,000 characters and 24,000 folded: 0.25 s each at most. A project that raises the limit to 20,000 accepts that such a line, which nobody writes by accident, holds the messaging bridge's loop for those 3.7 s: `/remind` and a free line are read on that thread. That is why the highest value is 20,000. Not measured: a whole turn of the bridge.

**An answer is measured with the line it completes.** The answer to a question about a reminder is read together with the line that was kept, and that line is kept again. Each text alone could be within the limit while the line grew with no end (a reviewer reached 64,000 characters in seven answers). So past the limit for the two together the question is dropped, as for any line that does not answer it, and the text is a line of its own.

**Where it is asked.** On a messaging app, by the row `text-too-long` of the turn order, after the sender is known and before the parse: a sender who is not listed is told nothing, and a file whose caption is too long is refused with it and never fetched. On every shell, by `say` before the line is stored, by `request`, by `answer` and by the person's own line of `remind`. A line that waited in the page's queue while the limit went down is told as any queued line that is dropped.

**What is a person's text:** a message, a caption, an e-mail to the project's mailbox, the line of `/remind`, a line kept while the router works, a line on the page, in the terminal or through MCP, the text of a request (also from a file, `--text-file`, or stdin) and the answer to a decision.

**What is not, and keeps its own limit:**

| Text | Why it is out |
|---|---|
| the content of a file, a document, mail that is read, what a skill writes | content, never read as a command |
| the edited text of an approval | it is the content that will be sent, bound by its own kind |
| the note of a rejection, the notes of an event | stored as they are, read by no reader of a line |
| the question of a search or about a file, the project's instructions, a profile, the parameters of a flow, the body of an e-mail to send | each has a limit of its own already, checked before it is read |
| the text of a card on the project's task board | the person writes it in another tool and it arrives as a document of that tool; no reader of a line sees it. There is nobody to answer at that moment |
| a forwarded message | it is someone else's text and is never read as a line |

**E-mail.** The provider cut a long e-mail at 8,000 characters and added a line saying so. It no longer cuts: past 20,000 characters it says only how long the text is, so the sentence can say it. An older provider with this runtime sends a cut text of a little over 8,000 characters, which the default limit refuses. This provider with an older runtime gives an update with no text, which is ignored (a file that came with it is still taken, with no caption): nothing is done with half a message. One case is still told to nobody: a message with no plain text whose HTML is over 200,000 characters is dropped with a line in the log, as before.

**The sentence replaces nothing the person typed.** In the terminal the text stays where it was typed, and on the page it is kept too: back in the field of the Team column, among the "not sent" lines of an agent's chat. The page does not yet show the sentence there (the Team column says the service is unreachable): that is a change of `interface/`, which this slice does not touch. In both the way out is a file of the project named in the request, or a higher `text_limit`; in a messaging app it is a file, where the app takes files, or shorter parts.

**Rejected.** Cutting: the person would get an answer to half of what they said. A folded bound equal to the limit (above). A number per channel: one person, one rule. A counter or an audit row: no other refusal of a line's form has one; the log says that a text was refused, never the text.
