from bisect import bisect_left
from dataclasses import dataclass

STRING = "string"
HASH = "hash"
LIST = "list"


class LinearMap:
    # hash fields as a list of [field, value] pairs
    def __init__(self):
        self._pairs = []

    def _find(self, name):
        for position, pair in enumerate(self._pairs):
            if pair[0] == name:
                return position
        return -1

    def get(self, name):
        position = self._find(name)
        return None if position < 0 else self._pairs[position][1]

    def set(self, name, value):
        position = self._find(name)
        if position >= 0:
            self._pairs[position][1] = value
            return False
        self._pairs.append([name, value])
        return True

    def items(self):
        for name, value in self._pairs:
            yield name, value


@dataclass
class Entry:
    kind: str
    value: object
    expire_at: float = None

    def is_expired(self, now):
        return self.expire_at is not None and now >= self.expire_at


class SortedIndex:
    def __init__(self):
        self.keys = []
        self.entries = []

    def _locate(self, key):
        position = bisect_left(self.keys, key)
        found = position < len(self.keys) and self.keys[position] == key
        return position, found

    def get(self, key):
        position, found = self._locate(key)
        return self.entries[position] if found else None

    def put(self, key, entry):
        position, found = self._locate(key)
        if found:
            self.entries[position] = entry
        else:
            self.keys.insert(position, key)
            self.entries.insert(position, entry)

    def remove(self, key):
        position, found = self._locate(key)
        if found:
            del self.keys[position]
            del self.entries[position]
        return found

    def clear(self):
        self.keys.clear()
        self.entries.clear()

    def range(self, start, end):
        # empty start or end means no limit
        position = bisect_left(self.keys, start) if start else 0
        while position < len(self.keys):
            key = self.keys[position]
            if end and key > end:
                break
            yield key, self.entries[position]
            position += 1
