from kvstore.storage import DATA_FILE, AppendLog


class Database:
    def __init__(self, path=DATA_FILE):
        self.keys = []
        self.values = []
        self.log = AppendLog(path)
        for record in self.log.replay():
            self._apply(record)

    def close(self):
        self.log.close()

    def execute(self, words):
        handler = getattr(self, "_cmd_" + words[0].lower(), None)
        if handler is None:
            return [f"ERR unknown command '{words[0]}'"]
        return [handler(words[1:])]

    def _find(self, key):
        for position, existing in enumerate(self.keys):
            if existing == key:
                return position
        return -1

    def _apply(self, record):
        op, args = record[0], record[1:]
        if op == "SET":
            position = self._find(args[0])
            if position >= 0:
                self.values[position] = args[1]
            else:
                self.keys.append(args[0])
                self.values.append(args[1])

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
        position = self._find(args[0])
        return "" if position < 0 else self.values[position]