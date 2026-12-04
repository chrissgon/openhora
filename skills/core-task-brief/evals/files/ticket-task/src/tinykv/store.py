"""A small in-memory key-value store."""
import time


class Store:
    def __init__(self, clock=time.time):
        self._data = {}
        self._expiry = {}
        self._clock = clock

    def set(self, key, value, ttl=None):
        self._data[key] = value
        if ttl is None:
            self._expiry.pop(key, None)
        else:
            self._expiry[key] = self._clock() + ttl

    def get(self, key):
        return self._data.get(key)

    def delete(self, key):
        self._data.pop(key, None)
        self._expiry.pop(key, None)
