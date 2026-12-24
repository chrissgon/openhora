"""A stop handler runs in the main thread, on top of whatever that thread was doing, a change of the sets of
evals/execution.py under GROUPS_LOCK included: stop_all_groups() must not wait for its own thread. Offline."""
from __future__ import annotations

import importlib.util
import threading
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "execution.py"


def test_a_stop_on_top_of_the_thread_that_holds_the_groups_lock_does_not_hang():
    spec = importlib.util.spec_from_file_location("workbench_eval_execution_groups_probe", SCRIPT)
    kit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(kit)

    def interrupted():
        with kit.GROUPS_LOCK:  # the "signal" lands here
            kit.stop_all_groups(grace=0.1)
    thread = threading.Thread(target=interrupted, daemon=True)
    thread.start()
    thread.join(10)
    assert not thread.is_alive(), "stop_all_groups waited for its own thread"
