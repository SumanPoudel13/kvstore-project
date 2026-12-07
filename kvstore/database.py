import copy
import math
import time

from kvstore.index import STRING, Entry, SortedIndex
from kvstore.storage import DATA_FILE, AppendLog


class Database:
    def __init__(self, path=DATA_FILE, clock=time.time):
        self.index = SortedIndex()
        self.clock = clock
        self.log = AppendLog(path)
        for record in self.log.replay():
            self._apply(record)
        self._snapshot = None
        self._pending = []

    def close(self):
        self.log.close()

    def execute(self, words):
        handler = getattr(self, "_cmd_" + words[0].lower(), None)
        if handler is None:
            return [f"ERR unknown command '{words[0]}'"]
        result = handler(words[1:])
        return result if isinstance(result, list) else [result]

    def _apply(self, record):
        op, args = record[0], record[1:]
        if op == "SET":
            self.index.put(args[0], Entry(STRING, args[1]))
        elif op == "DEL":
            self.index.remove(args[0])
        elif op == "EXPIREAT":
            entry = self.index.get(args[0])
            if entry is not None:
                entry.expire_at = args[1]

    def _write(self, record):
        self._apply(record)
        if self._snapshot is not None:
            self._pending.append(record)
        else:
            self.log.append([record])

    def _live(self, key):
        # expired keys are removed when they are next looked up
        entry = self.index.get(key)
        if entry is not None and entry.is_expired(self.clock()):
            self.index.remove(key)
            return None
        return entry

    def _cmd_set(self, args):
        if len(args) < 2:
            return "ERR wrong number of arguments"
        self._write(["SET", args[0], " ".join(args[1:])])
        return "OK"

    def _cmd_get(self, args):
        if len(args) != 1:
            return "ERR wrong number of arguments"
        entry = self._live(args[0])
        return "" if entry is None else entry.value

    def _cmd_del(self, args):
        if not args:
            return "ERR wrong number of arguments"
        removed = 0
        for key in args:
            if self._live(key) is not None:
                self._write(["DEL", key])
                removed += 1
        return str(removed)

    def _cmd_exists(self, args):
        if not args:
            return "ERR wrong number of arguments"
        return str(sum(1 for key in args if self._live(key) is not None))

    def _cmd_mset(self, args):
        if not args or len(args) % 2:
            return "ERR wrong number of arguments"
        for position in range(0, len(args), 2):
            self._write(["SET", args[position], args[position + 1]])
        return "OK"

    def _cmd_mget(self, args):
        if not args:
            return "ERR wrong number of arguments"
        lines = []
        for key in args:
            entry = self._live(key)
            lines.append("" if entry is None else entry.value)
        return lines

    def _cmd_expire(self, args):
        if len(args) != 2:
            return "ERR wrong number of arguments"
        try:
            seconds = int(args[1])
        except ValueError:
            return "ERR value is not an integer or out of range"
        if self._live(args[0]) is None:
            return "0"
        if seconds <= 0:
            self._write(["DEL", args[0]])
        else:
            self._write(["EXPIREAT", args[0], self.clock() + seconds])
        return "1"

    def _cmd_ttl(self, args):
        if len(args) != 1:
            return "ERR wrong number of arguments"
        entry = self._live(args[0])
        if entry is None:
            return "-2"
        if entry.expire_at is None:
            return "-1"
        return str(math.ceil(entry.expire_at - self.clock()))

    def _cmd_begin(self, args):
        if self._snapshot is not None:
            return "ERR transaction already in progress"
        self._snapshot = copy.deepcopy(self.index)
        self._pending = []
        return "OK"

    def _cmd_commit(self, args):
        if self._snapshot is None:
            return "ERR no transaction in progress"
        if self._pending:
            self.log.append([["BEGIN"], *self._pending, ["COMMIT"]])
        self._snapshot, self._pending = None, []
        return "OK"

    def _cmd_abort(self, args):
        if self._snapshot is None:
            return "ERR no transaction in progress"
        self.index = self._snapshot
        self._snapshot, self._pending = None, []
        return "OK"

    def _cmd_range(self, args):
        if len(args) != 2:
            return "ERR wrong number of arguments"
        now = self.clock()
        keys = [
            key
            for key, entry in self.index.range(args[0], args[1])
            if not entry.is_expired(now)
        ]
        return keys + ["END"]