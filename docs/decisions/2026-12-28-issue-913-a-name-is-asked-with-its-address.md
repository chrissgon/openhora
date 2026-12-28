## 2026-12-28: a name of the person's own list is asked with its address (issue-913; part 2 only)

**Decision.** The person writes a list of names and addresses in `<data_dir>/contacts.json`. A new e-mail or draft that names a person brings a numbered question with each name that fits and its full address, also when only one fits; the number, an ordinal word or any name of that address chooses (read as the answer to any numbered question), and the approval request opens as before. A picked address has the origin `contact`, is allowed for `to` alone, and is never sent to the model.

**Why a question and never a card.** The reading gives the recipient as one word, so code cannot know that "Ana" is the whole name the person wrote: with only "Ana" in the list, a card opened straight from the name could go to the wrong person.

**This departs from the issue**, which asks for a `contacts` key in `runtime.json`. That file is in the project's folder and is committed when the project keeps its documents in git, so private addresses would go to a repository. The list is a file of its own in `data_dir`, which the runtime refuses inside a project.

**Rejected.** Opening the card when one name fits (above). A recipient of several words in the interpreter's answer (it changes the served catalog and needs a measurement; it is what a later package needs to drop the question). `--widen` or an accepted hash for the list (a contact gives no new right, and each use shows the address twice). A command that adds contacts. Several numbers in one answer. A list of words that end a name (issue 1071).

**Known limits.**
- An open approval request does not follow the list: it sends to the address it shows. A contact corrected later needs a new request.
- The messaging app keeps the question's text, with the addresses, as it already keeps the approval request.
- A right to read taken away while the question is open: an answer that picks nothing repeats the question as it was shown, with its addresses.
- A name of several words given as one value picks only the contact whose whole name it is; a spelling one letter away is not tried for it.
- One person is picked from a question. For more than one, the addresses are typed, as the question says; a second name that is not in the list is not mentioned.
- On a waiting card, a change of recipient by a name is still refused.
