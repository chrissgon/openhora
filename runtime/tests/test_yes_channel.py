"""A yes of the person to a video's sounds, media or draft, or to a sound that is kept, needs the terminal or the page by name (packages
CONSENT-CHANNEL-1 and YES-CHANNEL-2). Offline. Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_yes_channel.py
"""
from __future__ import annotations

import pytest

import standin_tree as st
from test_ops_flows import world  # noqa: F401  (the fixture of the flows' tests)

ops = st.load("ops")
ops_core = st.load("ops_core")
HASH = "a" * 64
NO_CHANNEL = "a yes of the person is given in the terminal or on the page"
YES = {"video_draft_approve": ((1,), {"hash": HASH}), "video_audio_approve": ((1,), {"hash": HASH}), "video_media_approve": ((1,), {"hash": HASH}),
       "video_media_approve_asset": ((1, "s1", HASH), {"confirm": HASH[:12]}), "audio_keep": (("f" * 12, 1), {"confirm": True}),
       "audio_starter": ((), {"confirm": True}), "audio_import": (("/nonexistent/sound.wav", "music", "my own track"), {"confirm": True})}


def said(world, name, channel, **more):  # noqa: F811
    given, _ = YES[name]
    with pytest.raises(ops_core.OpsError) as refused:      # nothing of this project exists, so what passes the channel is refused by what comes after
        getattr(ops, name)(world["path"], *given, channel=channel, **more)
    return str(refused.value)


@pytest.mark.parametrize("name", YES)
def test_a_yes_from_a_call_that_names_no_channel_is_refused_and_a_look_is_not(world, name):  # noqa: F811
    _, yes = YES[name]
    assert said(world, name, None, **yes).startswith(NO_CHANNEL)
    for channel in ("messaging", "mcp", "chat", ""):
        assert "in the terminal" in said(world, name, channel, **yes)
    assert NO_CHANNEL not in said(world, name, None), "a look carries no yes"
    assert NO_CHANNEL not in said(world, name, "terminal", **yes)


@pytest.mark.parametrize("channel", [None, "", "chat", "mcp", "messaging", "Terminal"])
def test_a_standing_approval_a_resume_and_a_move_up_need_the_terminal_or_the_page_by_name(world, monkeypatch, channel):  # noqa: F811
    """Package YES-CHANNEL-2. Each is refused before anything is written; a look and a brake stay open."""
    path, steps = world["path"], st.load("ops_steps")
    monkeypatch.setattr(ops, "_policy_file", lambda cfg, file: (file, file))
    monkeypatch.setattr(ops, "_policy_bounds", lambda rel, real, agent: {"policy": "posts"})
    monkeypatch.setattr(ops, "_sha256", lambda real: HASH)
    context = ops_core.context
    monkeypatch.setattr(ops_core, "context", lambda project: {**context(project), "cfg": {**context(project)["cfg"], "area_agents": {"marketing": {}}}})
    policy = lambda **more: ops.approve_policy(path, "docs/posts.json", "marketing", expires="2999-01-01", **more)
    assert policy(channel=channel)["sha256"] == HASH, "a look carries no yes"
    for named in (channel, "page"):
        with pytest.raises(ops_core.OpsError, match="a standing approval is given in the terminal"):
            policy(sha256=HASH, channel=named)
    with pytest.raises(ops_core.OpsError, match="needs --expires"):      # the terminal passes, and meets the next rule
        policy(sha256=HASH, channel="terminal")
    with pytest.raises(ops_core.OpsError, match="a routine is resumed in the terminal or on the page"):
        ops.routine_resume(path, 1, channel=channel)
    assert steps.set_steps_mode(path, "stopped", channel=channel)["mode"] == "stopped", "a brake is never withheld"
    with pytest.raises(ops_core.OpsError, match="started again in the terminal or on the page"):
        steps.set_steps_mode(path, "autonomous", channel=channel)
    assert steps.steps_mode(ops_core.context(path)) == "stopped"
    assert steps.set_steps_mode(path, "autonomous", channel="page")["mode"] == "autonomous"
