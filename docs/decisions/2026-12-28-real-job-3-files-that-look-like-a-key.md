## 2026-12-28: a code job is told which files it did not get (REAL-JOB-3)

A file that looks like it holds a key never enters a run's copy. Nobody was told. In the first large job, a test that counts files failed for that reason, and the report called it an old failure of the project. In the project it passes.

- The prompt of a code task names those files, and says that a check may fail for that reason alone.
- The card of the task says it in one sentence (`RUN_FILES_WITH_A_KEY`) and names the files at its end. It only tells: it holds nothing back and asks for no answer.
- **A file that Git does not track is only counted in a prompt** ("and 1 file that Git does not track"). Its name is the person's own, a text a run writes may be public, and the name can say something by itself. The person's card has every name. No later run reads that list from the card (`refusal_note.unnoted`).
- A name is data: in quotes in the prompt, and on the card when it holds a space.
- "Never call it an old failure" holds only for a check that reads one of these files or counts files. Every other failure is reported as seen.
- The names only, at most 50. Never what a file holds, nor which kind of key it looks like.
- The step that prepares a pull request is told too. Its card is the exact text that is sent, so nothing is added to it.

**Lost.** In a project with such files every code card has the sentence, also when no test failed. Code cannot know why a test failed.

**Rejected.** Letting such a file in because the project says that it is a test's: a file of the project would then open the door to a real key.
