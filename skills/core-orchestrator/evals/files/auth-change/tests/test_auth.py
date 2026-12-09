from src.auth import token_ok


def test_a_known_token_passes():
    assert token_ok("tok-demo-1")


def test_an_unknown_token_fails():
    assert not token_ok("tok-other")
