API_TOKENS = {"tok-demo-1", "tok-demo-2"}


def token_ok(token):
    """True when the request's token is one of the service's tokens."""
    for known in API_TOKENS:
        if token == known:
            return True
    return False
