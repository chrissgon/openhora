## 2026-12-28: `adapters/api` is deleted and the social handler's loaders stay (CONS-2b)

Nothing in the repository started `adapters/api/run-agent.sh` or `run_agent.py` but its own tests: its last caller went with the first runtime (2026-10-28). The folder is deleted. The contract of `run-agent.sh` stays, and `claude-code` implements it.

One thing in the folder was still read: its manifest, which alone registered `ANTHROPIC_API_KEY` as paid by use. Without it, `claude-code` with that key would have no known billing, and such a run is refused. The registration moves to `adapters/claude-code/adapter.json`, whose command-line tool can use the key. No model of the gate file uses it. Dropping the registration was rejected: it changes what the daily limit knows about the key, for no gain.

`load_resolution` and `load_redact` of `runtime/handlers/social.py` stay: they are in use. A scheduled job runs copies of `social.py`, `redact.py` and `resolve.py` from one folder, the ones the person approved and that are checked by hash at each firing, so the loaders look beside the script first; a test now holds that. Deleting them stops the social agent and its credential check; loading from two folders up would stop the scheduled job or run files the person did not approve. Moving the handler to `resolve.call` belongs to the rest of CONS-2b (#878).

Limit of the proof that nothing calls the adapter: it covers this repository, not a person's own script outside it.
