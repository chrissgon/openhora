"""calls() of the stand-in tree (standin_tree.py): what it answers when calls that run at the same time append their lines
out of the order of their numbers. Offline: the stand-in adapter's own script, no model call."""
from __future__ import annotations

import subprocess

import standin_tree as st

# Holds call number 1 between taking its number and appending its line, until another call has appended.
HOLD = ('if [ "$n" = 1 ]; then i=0; while [ ! -s "$here/calls.txt" ] && [ "$i" -lt 200 ]; do sleep 0.05; i=$((i + 1)); done; fi\n'
        'echo "$skill $n" >> "$here/calls.txt"')


def test_two_calls_that_append_out_of_order_are_listed_by_their_numbers(tmp_path):
    adapter = tmp_path / "adapter"
    adapter.mkdir()
    script = adapter / "run-prompt.sh"
    assert st.ADAPTER.count('echo "$skill $n" >> "$here/calls.txt"') == 1
    script.write_text(st.ADAPTER.replace('echo "$skill $n" >> "$here/calls.txt"', HOLD), encoding="utf-8")
    prompt = tmp_path / "prompt.txt"
    prompt.write_text("Do the work.\n", encoding="utf-8")
    running = []
    for at in (1, 2):
        cwd, out = tmp_path / f"cwd-{at}", tmp_path / f"out-{at}"
        cwd.mkdir()
        out.mkdir()
        running.append(subprocess.Popen(["sh", str(script), "-", str(prompt), "-", str(cwd), "-", "-", "-", str(out)]))
    assert [call.wait(timeout=30) for call in running] == [0, 0]
    assert (adapter / "calls.txt").read_text() == "none 2\nnone 1\n"   # the race, forced
    assert st.calls(adapter) == ["none 1", "none 2"]


def test_the_order_between_skills_stays_the_order_of_the_file(tmp_path):
    (tmp_path / "calls.txt").write_text("demo-writes 1\nrouter 2\ndemo-asks 1\nrouter 1\ndemo-writes 2\n")
    assert st.calls(tmp_path) == ["demo-writes 1", "router 1", "demo-asks 1", "router 2", "demo-writes 2"]
