## 2026-12-29: the lists that guard paths compare in the form a disk reads (REAL-JOB-2-REPAIRS-9)

The project's protected paths, a tool's settings, the names that say a key and the state file are now compared in the one form a disk may read them, on every machine.

**Decision.** That form (`path_rule.on_disk`) has no case, one form of each accent, and no dot or space at the end of a name. It is asked beside the comparison as written, never instead of it. The configuration, the instructions, the profiles, the flows and the local folder follow the same rule. A change may be made on one machine and land on another, so the machine is not asked. A tool's settings and the names a set takes are asked again before the commit, as the protected paths are. One refusal too many is the safe side.

**A tool's settings.** A name that begins with a dot is refused in every spelling, on the way into a copy too. Another name of the list, `CONTEXT.md` for example, is refused as it is written there; in another spelling a new file is refused, and a file the project already has under that very spelling, such as `docs/context.md`, may be changed. Reading a change to an existing `context.md` goes on being the person's, as today.

**Looked at and left.** The lists that allow (`--allow` of the code provider, the files of a standing policy, a skill's declared outputs) stay exact: there the exact comparison is the narrow one. `same_file_key` does not change, since the code provider has the same function.

**Cost.** On Linux two files that differ only in case are both refused when one is protected. An entry with a class of capitals (`[A-Z]*.md`) now covers `lower.md` too. A file named `SOMETHING.KEY` does not enter a copy.
