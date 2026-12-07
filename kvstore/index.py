from bisect import bisect_left
from dataclasses import dataclass

STRING = "string"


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

    def range(self, start, end):
        # empty start or end means no limit
        position = bisect_left(self.keys, start) if start else 0
        while position < len(self.keys):
            key = self.keys[position]
            if end and key > end:
                break
            yield key, self.entries[position]
            position += 1