## 2026-12-29: the person can read the changed lines before the yes (SHOW-CHANGES-1)

The card of a large job said "Read the changes before you accept them", and listed files and hashes. No command showed the lines, so the person said yes twice without seeing them.

**Decision.** `python3 runtime/cli.py changes --project <project> --id <card>` shows them, for the review of a code job and for a pull request. Both cards say so in one line. The page comes in a second package.

- **What is shown is what is sent.** The change set must have the hash and the commit the card carries, and for a pull request its files, modes, removals and commit must be the document's. Else nothing is shown.
- **The change cannot hide its own lines.** A `.gitattributes` of the change can tell git that a program is "binary". So each file is compared alone, under two fixed names, in a private folder. A file with a zero byte is still no text: that is said, with its size and hash.
- **No setting of anybody starts a program.** Git compares outside the project, with the settings of the person, the machine and the shell off. In the project it only prints stored objects and may fetch nothing.
- **A key is not shown.** The old text was never searched before: a job may replace a file it never got because it looks like it holds a key. The whole block of a private key is left out, not its first line alone. Each hidden line is counted.
- **The old side decides what is hidden.** A line the change adds is always shown. The search passed it before, or the set is blocked. If the new text could be hidden, a job could call its file `id_rsa_tools.py`, or begin it like a private key, and send code that nobody saw.
- **What nobody can see is written as a code**, also a blank that is no space: two lines that look the same and are not would say nothing.

**The safety given up.** A line that holds a key by a form the search does not know is shown in the person's own terminal, where the file is theirs. A letter that looks like another letter, and a mark that sits on a letter, are not marked. A key of the old text that the new text holds in another place, without its BEGIN line, is shown as a new line, since it is about to be sent.

**Rejected.** The lines inside the card: they would be stored, cut on a phone, and read by later steps. A branch in the project: it writes there before the yes. A summary by a model: the person has one, and needs the lines. A yes only after the lines were opened: it proves an opened page and not a reading.
