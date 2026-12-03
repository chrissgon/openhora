from tinykv.store import Store


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def test_get_missing_key():
    assert Store().get("a") is None


def test_get_without_ttl_is_kept():
    clock = Clock()
    store = Store(clock)
    store.set("a", 1)
    clock.now += 10_000
    assert store.get("a") == 1


def test_get_expired_key_returns_none():
    clock = Clock()
    store = Store(clock)
    store.set("a", 1, ttl=5)
    clock.now += 6
    assert store.get("a") is None
