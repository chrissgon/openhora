"""A yes of the person to a video's sounds, media or draft, or to a sound that is kept, needs the terminal or the page by name (package
CONSENT-CHANNEL-1). Offline. Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_yes_channel.py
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
