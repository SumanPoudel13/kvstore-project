from kvstore.index import STRING, Entry, SortedIndex
from kvstore.storage import DATA_FILE, AppendLog


class Database:
    def __init__(self, path=DATA_FILE):
        self.index = SortedIndex()
        self.log = AppendLog(path)
        for record in self.log.replay():
            self._apply(record)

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

    def _write(self, record):
        self._apply(record)
        self.log.append([record])

    def _cmd_set(self, args):
        if len(args) < 2:
            return "ERR wrong number of arguments"
        self._write(["SET", args[0], " ".join(args[1:])])
        return "OK"

    def _cmd_get(self, args):
        if len(args) != 1:
            return "ERR wrong number of arguments"
        entry = self.index.get(args[0])
        return "" if entry is None else entry.value

    def _cmd_del(self, args):
        if not args:
            return "ERR wrong number of arguments"
        removed = 0
        for key in args:
            if self.index.get(key) is not None:
                self._write(["DEL", key])
                removed += 1
        return str(removed)

    def _cmd_exists(self, args):
        if not args:
            return "ERR wrong number of arguments"
        return str(sum(1 for key in args if self.index.get(key) is not None))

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
            entry = self.index.get(key)
            lines.append("" if entry is None else entry.value)
        return lines

    def _cmd_range(self, args):
        if len(args) != 2:
            return "ERR wrong number of arguments"
        return [key for key, _ in self.index.range(args[0], args[1])] + ["END"]