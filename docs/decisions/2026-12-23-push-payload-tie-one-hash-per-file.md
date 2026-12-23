## 2026-12-23: a push document records one hash per file, and the provider commits the bytes that were checked (PUSH-PAYLOAD-TIE, #1273)

**The decision.** An effect document of the kind `push` records the sha256 of every file it commits (`files_sha256`, by repository path) and of the commit message (`message_sha256`). `payload_sha256`, which every document has and the action records, is one hash of those. After the bounds and before any provider call, `runtime/effect_commit.py` copies each file to the operation's private folder while it hashes the bytes, and refuses by the file's repository path when one differs. The provider is given the copies. This closes the gap of limit L15 (principle 11): the hash was written and never compared with what was committed.

**Why one hash per file.** A document names several files (the list of posts and its images). One hash over the set says that something moved; a hash per file says which. The one hash of the whole is kept beside them because the action has one column for it, and there it now covers the images too.

**Why the message too.** It is content that becomes public with the commit, and its file can change in the same way.

**The form is closed.** The arguments are `--repo`, `--branch` and `--message-file` once and `--file` once per file. Before this change another form of a flag only the operation may add (`--allow=**`) passed the check of the reserved flags, which compares whole words. `files` names each `--file` path once, and the target is the repository and branch of the arguments, so the bounds are checked on what is sent.

**Rejected.** One hash over the whole set alone: the refusal cannot name the file. A flag of the code provider with the expected hash: the check would run inside the provider, after the first call, and every provider would have to carry it. Checking the original files and then handing over their paths: a file can change between the check and the commit. Raising the other kinds to the same form: the reply commits one text and already compares it.

**No migration.** A document lives for one run of its handler, so none in the old form is kept anywhere; one that is handed over is refused with exit 2 and the name of the key it lacks.

**Known limits.** A process of the same user can still change the private copies while the operation runs, as for the reply kind. A process stopped by a signal during the operation (the handler's time limit ends the command line this way) leaves the private folder `wb-policy-*` in the temporary folder, with the copies, readable by the same user alone; for a push that can be 50 files of 5 MB. A handler that writes a wrong document with matching hashes is not caught here: the bounds of the standing approval are what holds it.

**Not run.** No real repository and no push: the tests are offline, with the stand-in code provider.
