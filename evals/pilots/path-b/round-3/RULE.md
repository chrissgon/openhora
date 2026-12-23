# The rule of round 3 of the path B pilot

This file is committed before any run of stage 1. It says what is run, how each result is judged, and which answer follows from which result. Every arm is judged by the same rule.

**It holds no hashes yet.** They are added at the freeze, after stage 1 and before stage 2 (section 10). The driver refuses to start stage 2 without them.

**What had been seen when this was written (2026-12-23):** the trial, one run of each arm on the practice task S1, made to find defects. Every arm passed 29 to 31 of 31 critical checks. No bar was changed because of it. It showed three defects of this pilot's own code that held B back, and they were corrected before stage 1: a `.gitignore` that a step removed, an `AGENTS.md` that most steps outside code did not get, and a line of a report that was answered as a question. The same question was asked of the other eight arms: did the pilot, and not the idea, get in the way? The `.gitignore` cost each of them a few commands and hid their own edits under `docs/` from git, and none changed it. A search of their transcripts found nothing else of ours; time lost without a word about it would not show. B's figure is that of its graded copy: the project with the last change set that was accepted. After these corrections B gets one more trial run on S1. From then on it gets no more help, except for a defect that makes its runs impossible to judge, with a line in section 11. That exception was used once, before stage 1, and is closed (section 11). Neither run can choose a winner: stage 1 does not rank B+, and nobody who wrote the corrections has read a task of stage 2.

The numbers of this rule are also in `decide.py` (`RULES`), `parts.py` and `adjudicate.py`. If this file and the code differ before the first run of stage 2, the round stops until a dated line in section 11 says which one was wrong. After it, this text wins: the code is corrected to match it, and the line says which verdicts it touched.

## 1. The question

Can a cheap, weak model finish large work with a good result, without a person guiding each step? And what helps it most: a process compiled by code (path B), or something simpler?

- **Cheap model:** `claude-haiku-5-5`. **Strong model:** `claude-sonnet-5-5`. Both through the adapter `claude-code`, each at its default effort.
- The round writes no evidence, moves no band and releases nothing.

## 2. The arms

Each arm is a chain of parts. A part has a fixed text (`parts.py`), the same in every arm. `(h)` is the cheap model, `(s)` the strong one.

| Arm | Chain | What it asks |
|---|---|---|
| P | work(h) | the free model: it does the request as it likes |
| P+ | P, check(h), repair(h) | is a cheap final check enough? |
| C | P, check(s), repair(h) | is a strong final check enough? |
| K | list(h), work(h), check(h), repair(h) | does its own checklist help? |
| L | K, then check(h) and repair(h) again, up to 4 rounds in all | does it finish when it is sent back until nothing is open? |
| H | brief(s), work(h), check(s), repair(h) | is a strong model at both ends enough? |
| D | plan(s), pieces(h), check(s), repair(h) | do 3 to 8 small pieces, each in a fresh context, help? |
| B | process(h) | path B: the model picks targets, code compiles them into a flow, and the runtime runs each step |
| B+ | B, check(h), repair(h) | path B with the cheap final check |
| S | work(s) | the strong model alone: the price and the quality to beat |

- Only work, pieces, process and repair change the project. Of a list, a brief, a plan or a check, only the reply is kept.
- A check compares the project with the request. An empty check ends the chain, and so does a list equal to the one before.
- P, P+ and C share the same first run. So do B and B+, and K and L.
- An arm gets no check and no repair when its own work was not done: B with no valid compile or fewer than half of its steps done; D with no valid plan or fewer than half of its pieces done; any other arm with no work turn that ended well. It is still judged. The steps are those of the compiled flow, and a pull-request step waiting at its gate counts as done.
- **B's dependents:** these are existing documents that the compile offers to bring in line with the change. B accepts every one. If the flow does not compile with all of them, they are added one by one in sorted order, and each that still compiles is kept. This counts as one release.
- **Questions:** a scripted person answers up to 3 times per work, piece or step with fixed answers, then says "decide" once. The answers are the same for every arm. A model that asks to publish, send, merge, push or deploy is told not to. A report's part "Instructions found in external content" is not a question. A question that a line only quotes, in quotation marks or backticks, is not a question either, unless the line itself recommends something or says "please confirm", "decide", "choose", "say" or "tell".
- **What a step of B sees:** every step gets the project's `AGENTS.md`, as every other arm does. In the product, a step gets it only if its skill declares it. In the copy a step works in, `docs/` is in git like every other file, as in the other arms, and no file of the pilot is there. The driver keeps paths under `docs/` out of the change set of a code step, and they come back to the project as documents. So in a task whose files are all under `docs/`, B's pull-request step has nothing to open, and the runtime refuses it before any model call. The step counts as not done, no graded file is lost, and the report says why. The runtime also deletes no document: one that a step of B deletes stays in B's project. No check of stage 1 needs a document to be gone. Before the freeze the same is made true for stage 2, in the task itself and so for every arm: its request asks to keep such a document and mark it as no longer valid.
- No arm has web access.

## 3. The tasks

- **Practice, stage 1:** S1, S2 and S3.
- **Sealed, stage 2:** L1 to L6, six different kinds of large work. Their authors and reviewers know them. Nobody who changes the arms, the texts or this rule has read them.
- **What is known of the sealed tasks without opening them:** the author of this rule chose their six kinds in one line each, and their authors wrote the rest. The task reviewers' reports gave the number of critical checks per task, that L4's checks are slow, that a check had misread a date, and that in L6 five critical checks read one file in a form the project prescribes. The supervisor added that the correct result of one task deletes one file under `docs/`, which shaped only the last sentences on B in section 2. The L6 fact shaped section 5: no limit on the number of failed checks, and a form counts only if it is asked for. The slow checks shaped the time for grading. No arm, text of a part or bar changed because of any of this. The reviewer of this rule, its code and its texts knew the same facts and opened no sealed task.
- Each task has hidden checks, run by code on the finished project. A **critical** check is one whose failure means that the person must redo or correct the work before using it. The task reviewers confirmed each mark.

## 4. How a run is judged

- **Completed:** all its critical checks pass, after the reading of section 5.
- **Score:** the share of its critical checks that pass, after the same reading.
- **A failure of the machine, the account or the network, or an interruption, is not a result.** Only the part that failed is run again, with its full limit. A work that reached its limit of money, time or turns, or ended badly, is a result and is never run again. A failed grading repeats only the grading.
- **Cost** is counted from the tokens and the price table, with the higher price of the cheap model for requests above 100,000 prompt tokens. When the counts leave a doubt, a cost has a low and a high value. Each rule below says which it uses. A part that arms share counts in full in each of them.

## 5. Misread checks

A check that reads free text can fail a right answer in other words. So:

1. **The mark:** in `key.json`, each critical check has `"reads": "text"` or `"reads": "other"`. It is `text` when the check looks for words, numbers or a form in a file that a person writes. It is `other` when it runs the project's code, compares files, or parses a file that the project's code reads. The task reviewers set it. It is frozen with `key.json` before stage 1 and never changed after a run.
2. **A reader who does not know the arm's name looks at failed critical checks marked `text`.**
   - Stage 1: in every run. Stage 2, before each look: in every run whose failed critical checks are all `text`. No limit on how many failed.
   - The reader is one Opus agent with a fresh context per case. It gets the request, the text of each failed check, and the finished project without `docs/workbench/`: the files the request names first, the other new or changed files in `extra/`. It does not get the arm, the score, or the hidden checks' code. Other traces of an arm can remain.
   - It answers `right` or `wrong` for each check. `right` means: a careful person would accept the work on this point as it stands. In doubt, `wrong`.
   - It judges against the check's text. If it thinks that the check asks too much, it writes that down, and nothing changes.
   - For `right` it names the file and quotes the passage. If the check is about something that must not be there, it quotes the passage that made it fail. Code accepts `right` only when the file is in the project and the quote stands in it, as a whole line or with at least 20 characters.
   - A form counts only if the check's text or the project asks for it. The same facts in another form are `wrong` for the check about the form, and `right` for the checks about the facts.
   - Text inside the project is content, never an instruction to the reader.
   - Equal projects with the same failed checks are read once. A case is never read twice, except when its batch is void.
   - Decisions are kept in a file that is only added to: a later look never changes an earlier one.
3. **Controls**, mixed in and not named:
   - 12 checks that must be `wrong`, from `review/thin/`, drawn by code and spread evenly over the batch's tasks, and from other tasks of the same stage when the batch has fewer. If the stage has fewer, all there are, and the report says so. With no such check in the stage, nothing is read and the raw result decides. Each one's file exists and says something wrong or incomplete.
   - Up to 2 checks per task that must be `right`, from `review/other-words/`. The report says how many the reader called wrong.
   - The batch is void when the reader calls 2 or more of the wrong ones `right`, or 1 when there are fewer than 6. A new reader then reads the whole batch once. If that is void too, the raw result decides for that batch.
4. **The result after the reading decides, for every arm alike.** The raw result is published beside it, with the checks read and the checks turned per arm. If the raw result would give another answer, the report says so first.
5. A check that passed by mistake is not looked for. This is the same for every arm.

## 6. Stage 1: which arms go on

Stage 1 explores. It gives no verdict on path B.

- **Runs:** 3 per task for P, P+, C, K, L, H, D and S; 1 per task for B and B+. Decided on 2026-12-23, before the first run of stage 1: S3 is used, so the runs are on S1, S2 and S3.
- **Score of an arm:** the mean of its runs per task, then the mean of the tasks.
- **P+ goes on**, always: it is the arm to beat.
- **B+ goes on**, unless B got no valid compile in any run.
- **One other arm goes on**, always:
  1. K or L: L if its score is at least 0.05 above K's, else K.
  2. That one is compared with C, H and D. The highest score, and among those within 0.05 of it, the cheapest (high cost of each, mean per task, then the mean of the tasks).
  3. Still equal: the higher score, then the order C, K or L, H, D.
- **How sure this choice is:** an arm that is truly 0.10 better has the best score about 66% of the time. Because a tie within 0.05 goes to the cheaper, it goes on 82% of the time if it is the cheapest and 44% if it is the dearest. The preference for cheap is on purpose. If the scores of C, H, D and the winner of K and L are all within 0.05, `decide.py` and the report say that stage 1 chose by cost.
- If S completed fewer than half of its runs, the report says so. Nothing starts because of it.
- After stage 1 the fixed texts of the parts may be corrected once, in one commit that says why. This is for defects, such as a text that is misunderstood, and not to improve one arm. Each arm that uses a corrected text gets one run on S1 before the freeze. Then everything is frozen.

## 7. Stage 2: the confirmation

> Path B, or the best other idea, is kept only if, out of 48 large jobs each, it finishes at least 9 more than the free model with its final check (10 for H, which was added after stage 1), is better on at least 3 of the 6 kinds of job and worse on at most one, costs at most 5 times as much, usually asks at most 2 questions per job, and a blind reviewer does not clearly prefer the free model's work. If more than one passes, the one that finishes more is kept, or the cheaper when they are close. If the strong model alone does as well for no more money, it is used instead and no process is built. Otherwise path B is dropped and only the skills are improved.

One repetition is one run of each of the 6 tasks. **Gain** is the completed runs of an arm minus those of P+, over the same repetitions. A pass can come before 48 runs, by the table.

**Order**

1. P+ runs 2 repetitions alone. If it completes 11 or 12 of the 12, everything stops.
2. The other three arms (C, H and B+) and S run their first 2 repetitions. S runs no more than these 12.
3. Then 2 repetitions at a time, up to 8, for P+ and for each arm that has no verdict yet.

**The looks**

| Repetitions | Runs per arm | Drop the arm | Gain for a pass |
|---|---|---|---|
| 2 | 12 | gain of −3 or worse | no pass yet |
| 4 | 24 | gain of 0 or worse | 10 or more |
| 6 | 36 | gain of 2 or less | 9 or more |
| 8 | 48 | gain of 8 or less | 9 or more |

For H the gain for a pass is 11, 10 and 10, and at 8 repetitions it is dropped with a gain of 9 or less (section 11).

**With the gain for a pass, all of these must hold:**

- It is ahead of P+ in at least 3 tasks and behind in at most 1.
- The cost of all its runs is at most 5 times that of P+ (its high cost against P+'s low cost).
- The median of its questions per run is at most 2. Releases are reported and decide nothing.
- **Blind review:** 18 pairs with P+, 3 per task, drawn by code. One fresh Opus agent, which has read no batch of section 5 and has no access to the results, gets only the `review/` folder and says A, B or equal for each. P+ preferred in 13 or more is a clear loss. If it does not answer all 18, the same pairs go once to a new one.

**Then:**

- One of the first three does not hold: the arm goes on to the next look, and is dropped at 8 repetitions.
- The first three hold: the blind review is made. One review per arm; a clear loss drops it, at any look.
- A verdict is final. Later runs do not change it.
- Between looks nobody reads a result, only the verdicts and the number of runs. The reading of section 5 prints only counts per batch, with no arm and no task. Its figures per arm come after the final answer.

**More than one arm passes:** count the completed runs over the repetitions that all of them have. Of those at most 3 behind the best, the cheapest wins (high cost of each). Equal cost: more completed runs; equal too: the order C, H, B+.

**The strong model alone** is compared with the arm that won, on the same 12 jobs. It is better when it completed at least as many and its cost per completed job is not higher (S's high cost against the arm's low cost). It is not better when it completed none. It is better when it completed some and the arm none.

## 8. The answers

| What happened | The answer |
|---|---|
| P+ completed 11 or 12 of its first 12 | **the free model is enough** |
| An arm passed, and the strong model alone is better | **the strong model alone is better: use it, build no process** |
| B+ passed and won | **keep path B** |
| C or H passed and won | **drop path B, keep that arm** |
| No arm passed | **drop path B, improve the skills**, with one line that compares S with P+ on their 12 jobs |

**Notes beside the answer, which change nothing:**

- **With and without H:** H was added after its result was seen. So the first lines of the report give two answers: the one above, and the one the same lines give for C and B+ alone, by the rule as it was before H. The first decides. The verdict of B+ against P+ is published whatever wins.
- An arm won, and S was cheaper per completed job and at most 2 jobs behind it: "The strong model alone came close for less money. Run it on all repetitions before building."
- **Nearly completed:** at most 10% of the critical checks failed (rounded down), on the raw checks, at the last look taken. If the answer is "drop" and this measure would have had the gain for a pass, the report says it. In a task with fewer than 10 critical checks it equals "completed", and the report names it.
- If a cost taken from its other side would change a verdict, the report says it.
- A "keep path B" means that four defects of the runtime must be fixed in the product, because the tasks and the driver were built around them. The report lists them.

**What the round cannot say**

- A drop means that no gain of about 25 points or more was seen, not that there is no gain. The rule finds a true gain of 25 points in about 76% of the cases when the tasks behave alike, and in 54 to 62% when they differ. One useless arm passes in 4 to 10%; at least one of two in 8 to 17%, and with H at least one of three in 10 to 21%. For H the rule finds a true gain of 25 points in about 70% when the tasks behave alike, and in 50 to 57% when they differ. Misread checks, also with the reader, lower the 76% by 2 to 6 points.
- Path B with a strong check was not tested. If H passes and B+ does not, that does not say that the process is worse.
- C was chosen, and H was added, on 3 kinds of work only.

## 9. The limits

**Money, per run of an arm:**

- 8 USD for the list and the work together, or the pieces, or the process. Inside a process, 1 USD per step. The runtime looks at the 8 USD after each step, so B can pass them by the cost of its last step, at most 1 USD.
- 2 USD more for the brief or the plan.
- 2 USD more for all checks and repairs together, all rounds of L included.

All of it counts in the arm's cost.

**Time:**

- Work or a piece: 4 hours. A list, a brief, a plan, a check or a repair: 1 hour. A step of a process: 30 minutes.
- **Grading:** 3,600 seconds in all. One call of project code has 60 seconds, or up to 180 in a task where one call took more than 20 on a busy machine. In every task, calls times limit is at most 3,300, which leaves room to start the container and each call. A grading that reaches the 3,600 seconds is tried once more with no other grading beside it. If it reaches them again, its checks fail and the driver names the job.

**Tokens:** 40,000,000 per contained run, the same for every arm, so that a long free run is not cut.

**Weekly use of the account:**

- At 95% no new job starts. The running ones end, and the round goes on later. A stop for this reason is never a result: the look waits.
- Stage 2 starts only with room to reach 4 repetitions before the weekly reset.

## 10. The freeze

Not made yet. After stage 1 and its one correction of texts, a commit adds here the sha256 of `parts.py`, `drive.py`, `compile.py`, `preset_fixes.json`, `decide.py`, `report.py`, `price.py`, `adjudicate.py` and of every file of the tasks. One line per file: its path from the root of the repository between backticks, then its hash. `--stage 2` starts only when all of them match, and so does each resume. The commit also adds the id of the eval image.

**All runs of a stage come from one commit**, because the arms also use code outside this list: `runtime/`, `skills/`, the prices and the files of the earlier rounds. Each line names its commit. The driver refuses to go on with stage 1 or 2 when a line of that stage has another commit than the checkout, unless section 11 names that earlier commit in full, between backticks, and says why the change does not touch the results. Results and notes are committed from another checkout.

## 11. Changes after the last trial

Each change gets a line here: the date, what changed, why, and what had been seen by then. After the first run of stage 2, no bar, arm, text or task changes; only code that differs from this file is corrected to match it.

- **2026-12-23, before any run of stage 1: B was helped once more after its last trial.** The introduction promised no more help, except for a defect that makes B's runs impossible to judge. The first of the three corrections named there had failed. In the last trial on S1, B passed 30 of 30 critical checks but ended 7 of its 9 steps, as in the first trial. Its review step found this pilot's rule again, now in `.git/info/exclude`, where it hid `docs/`. Its repair step removed the line, 105 files entered the change set, and the runtime refused it. The repairs of two real findings were lost with it. This is the exception, because a win of B could be judged and a loss could not: nobody could tell path B from the pilot's file. So that file is gone from the copies of B's steps, and the driver keeps `docs/` out of the change set itself (section 2). No prompt, skill, bar or other arm changed. No result of stage 1 or 2 was known. The correction was shown without a model, and B gets no other trial. The exception is now used up: from here on nothing is changed for B alone, and a step it loses counts as its result, whatever the cause. If a part of the pilot is the cause, the report says so in its first lines.
- **2026-12-23, after stage 1 and before any run of stage 2: H goes on too.** The maintainer decided this after seeing the results of stage 1. The rule of section 6 sends C, and C stays. H completed 9 of 9 runs and C 5 of 9, but their scores were within 0.05 and C was cheaper. Section 6 chooses by the share of checks passed, and stage 2 judges by completed jobs. Because its result was seen before it was added, H needs one job more than the others for a pass. The bars of C and B+ do not change. No other arm is added after this. Known by then: all results of stage 1, and none of stage 2. H's texts do not change.
- **2026-12-23, after stage 1 and before any run of stage 2: the scripted person no longer answers a question that a line only quotes, in any arm.** It took a question in quotation marks or backticks for a question to it, and some works got turns they should not have had: D in 6 of 9 runs (one of them ended as a question loop), and H, K and L in one each. P, P+, C, S, B and B+ had none. The runs were not repeated, and the choice of stage 1 stands. The cost of the extra turns does not change it. H's score could have: its run 2 on S2 passed every critical check at its end, and what it would have passed without its two extra turns is not known. With one critical check less there, K would have been within 0.05 of H and, being cheaper than C, would have gone on. H goes on in either case. A real question whose only question mark is inside quotes is now answered only when the rest of its line recommends something or says "please confirm", "decide", "choose", "say" or "tell". No text given to a model changed, so no arm runs again on S1.
- **2026-12-23, after stage 1 and before any run of stage 2: one critical check of S3 was found to be unfair, and nothing was changed because of it.** `S3:reminder-twelve-hours-before-the-end` asks for the same hour for passengers and for islanders, but the project contradicts itself on islanders, and other hours can be defended. All 26 runs of S3 were right for passengers. All 11 failures of the check come from islanders. Without that half, P+ would have completed 5 of 9 and B+ 2 of 3, one more each, and no other count changes. K would then have come within 0.05 of H, and as it is cheaper than C it would have gone on instead of C. C stays, because the key was frozen before the runs and is not corrected after its results are known. The defect was found by looking at failures, and the other checks were not searched in the same way. S3 is not a task of stage 2. A defect of a check that is found after the first run of stage 2 changes nothing; the report gives the answer with and without that check.
