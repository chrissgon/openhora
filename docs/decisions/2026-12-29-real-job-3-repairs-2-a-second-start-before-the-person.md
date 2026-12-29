## 2026-12-29: the step of a pull request starts once more before the person is called, and is not done without its pull request (REAL-JOB-3-REPAIRS-2)

In a real job a weaker model tried more than once to prepare a pull request and never reached the card to approve. In some tries it did not open the skill of the step and asked for a yes in words; in others it wrote the text in another form. The person read "unclassified" with nothing on what to do, and releasing that card ended the request as done with no pull request.

**Decision.**

- When a run of such a step ends with nothing the person can approve, code starts it once more by itself, in the same run: the new prompt says what was missing, names the skill to open and says that a yes in words opens nothing. The first start is set aside and counts in the limit of money of the run, as every start does. It does not start again when only the person can go on (a missing input, a question that recommends an answer), when the person stopped it, or when the step changed the work after an answer of the person, who may have asked for it. A new start that fails, or that the limit does not allow, leaves the card of the first.
- After that, a card says that the pull request was not opened, what an answer does, and that a yes there opens nothing. A question of this step says the same.
- Nobody and no mode releases that card: the task is done when its pull request is opened. The person answers, or cancels the request. A card stored before this is released as it was.

**Cost and loss.** At most one more start of a cheap step, against one more call to the person for each miss. A person who wanted to end the request as done without a pull request cannot: it ends cancelled, which is what happened.

**Not chosen.** To take a yes in words as the approval: the person approves exact content. To build the approval from the reply when the file is not there: nothing would say which text was meant.
