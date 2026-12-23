## 2026-12-23: The notice to each sender, and conversation covers every sender who holds `talk` (conversation-1c; issue #1071)

**The decision** (the maintainer, 2026-12-22 and 2026-12-23): conversation is on by default for every authorized sender of a messaging app, with a notice. The project's owner accepts it first (package 1b). A covered sender is a listed one who holds `talk`, or `interpret` without `talk`; the second keeps the reads asked in words it had and starts no work for the planning agent. Each sender is told before their first message in words is sent: that it goes to the AI service of another company, which may keep it; that the text of a waiting card may go too; and how to turn conversation off. It is told once for each sender and project, and again only when the terms of the route change.

**What changes in what leaves the machine.** Until now only a sender with `interpret` had a plain line read by the conversation's model. Now a sender with `talk` alone does too, after the notice: a reminder, a short line with a time, an event, an e-mail to write or act on, a file to create or replace. The maintainer accepted that list on 2026-12-23.

**What stays in code.** A button, a slash command, a yes or no that answers what is open, a number on a list and an exact id or address reach no conversation model. Every hard limit: an effect still needs the approval of its exact card, and a "yes" or a "no" to the notice approves and rejects no card. A line the bridge received before the notice was delivered is never sent unread.

A line over the model's limit (1,000 characters) is not read by the conversation's model: it goes to the planning agent as before, with no notice.

**Alternatives rejected.**

- Sending the first line and telling the sender afterwards: a line that was sent cannot be taken back, and the first one may be a private reminder or e-mail.
- Asking each sender for consent: the owner accepts for the project; the notice informs, and doing nothing leaves conversation on.
- Keeping the held line in the store or the queue: it stays in the bridge's memory for ten minutes and is lost on a restart, as the draft of a reminder does.
- A record per sender of the whole text of the notice: a keyed digest of the sender, a digest of each route's terms and the time of the delivery are enough.

**Not in this decision.** No backup model is named. The word lists that leave the path of conversation are later packages of issue #1071.
