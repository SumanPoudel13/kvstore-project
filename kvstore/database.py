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

    def _cmd_range(self, args):
        if len(args) != 2:
            return "ERR wrong number of arguments"
        return [key for key, _ in self.index.range(args[0], args[1])] + ["END"]