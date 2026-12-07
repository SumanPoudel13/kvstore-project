import copy
import math
import time

from kvstore.index import HASH, LIST, STRING, Entry, LinearMap, SortedIndex
from kvstore.storage import DATA_FILE, AppendLog

WRONGTYPE = "WRONGTYPE Operation against a key holding the wrong kind of value"
NOT_INTEGER = "ERR value is not an integer or out of range"


class CommandError(Exception):
    pass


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
        try:
            result = handler(words[1:])
        except CommandError as error:
            return [str(error)]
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
        elif op == "HSET":
            entry = self.index.get(args[0])
            if entry is None or entry.kind != HASH:
                entry = Entry(HASH, LinearMap())
                self.index.put(args[0], entry)
            entry.value.set(args[1], args[2])
        elif op in ("LPUSH", "RPUSH"):
            entry = self.index.get(args[0])
            if entry is None or entry.kind != LIST:
                entry = Entry(LIST, [])
                self.index.put(args[0], entry)
            if op == "LPUSH":
                entry.value.insert(0, args[1])
            else:
                entry.value.append(args[1])
        elif op == "INCRBY":
            entry = self.index.get(args[0])
            if entry is None:
                self.index.put(args[0], Entry(STRING, str(args[1])))
            else:
                entry.value = str(int(entry.value) + args[1])
        elif op in ("LPOP", "RPOP"):
            entry = self.index.get(args[0])
            if entry is not None and entry.value:
                entry.value.pop(0 if op == "LPOP" else -1)
                if not entry.value:
                    self.index.remove(args[0])
        elif op == "FLUSHDB":
            self.index.clear()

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

    def _typed(self, key, kind):
        entry = self._live(key)
        if entry is not None and entry.kind != kind:
            raise CommandError(WRONGTYPE)
        return entry

    def _cmd_set(self, args):
        if len(args) < 2:
            return "ERR wrong number of arguments"
        self._write(["SET", args[0], " ".join(args[1:])])
        return "OK"

    def _cmd_get(self, args):
        if len(args) != 1:
            return "ERR wrong number of arguments"
        entry = self._typed(args[0], STRING)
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
            lines.append(entry.value if entry and entry.kind == STRING else "")
        return lines

    def _cmd_expire(self, args):
        if len(args) != 2:
            return "ERR wrong number of arguments"
        try:
            seconds = int(args[1])
        except ValueError:
            return NOT_INTEGER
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

    def _cmd_hset(self, args):
        if len(args) < 3 or len(args) % 2 == 0:
            return "ERR wrong number of arguments"
        entry = self._typed(args[0], HASH)
        added = 0
        for position in range(1, len(args), 2):
            field, value = args[position], args[position + 1]
            if entry is None or entry.value.get(field) is None:
                added += 1
            self._write(["HSET", args[0], field, value])
            entry = self.index.get(args[0])
        return str(added)

    def _cmd_hget(self, args):
        if len(args) != 2:
            return "ERR wrong number of arguments"
        entry = self._typed(args[0], HASH)
        value = None if entry is None else entry.value.get(args[1])
        return "" if value is None else value

    def _cmd_hgetall(self, args):
        if len(args) != 1:
            return "ERR wrong number of arguments"
        entry = self._typed(args[0], HASH)
        lines = []
        if entry is not None:
            lines = [f"{field} {value}" for field, value in entry.value.items()]
        return lines + ["END"]

    def _push(self, op, args):
        if len(args) < 2:
            return "ERR wrong number of arguments"
        self._typed(args[0], LIST)
        for value in args[1:]:
            self._write([op, args[0], value])
        return str(len(self.index.get(args[0]).value))

    def _cmd_lpush(self, args):
        return self._push("LPUSH", args)

    def _cmd_rpush(self, args):
        return self._push("RPUSH", args)

    def _cmd_lrange(self, args):
        if len(args) != 3:
            return "ERR wrong number of arguments"
        try:
            start, stop = int(args[1]), int(args[2])
        except ValueError:
            return NOT_INTEGER
        entry = self._typed(args[0], LIST)
        items = [] if entry is None else entry.value
        # negative positions count from the end; stop is included
        if start < 0:
            start = max(len(items) + start, 0)
        if stop < 0:
            stop = len(items) + stop
        return items[start : stop + 1] + ["END"]

    def _counter(self, args, step):
        if len(args) != 1:
            return "ERR wrong number of arguments"
        entry = self._typed(args[0], STRING)
        try:
            current = 0 if entry is None else int(entry.value)
        except ValueError:
            return NOT_INTEGER
        self._write(["INCRBY", args[0], step])
        return str(current + step)

    def _cmd_incr(self, args):
        return self._counter(args, 1)

    def _cmd_decr(self, args):
        return self._counter(args, -1)

    def _cmd_flushdb(self, args):
        self._write(["FLUSHDB"])
        return "OK"

    def _pop(self, op, args):
        if len(args) != 1:
            return "ERR wrong number of arguments"
        entry = self._typed(args[0], LIST)
        if entry is None or not entry.value:
            return ""
        value = entry.value[0] if op == "LPOP" else entry.value[-1]
        self._write([op, args[0]])
        return value

    def _cmd_lpop(self, args):
        return self._pop("LPOP", args)

    def _cmd_rpop(self, args):
        return self._pop("RPOP", args)
