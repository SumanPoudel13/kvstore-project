import json
import os

DATA_FILE = "data.db"


class AppendLog:
    def __init__(self, path=DATA_FILE):
        self.path = path
        self._file = open(path, "a", encoding="utf-8")

    def append(self, records):
        self._file.write("".join(json.dumps(record) + "\n" for record in records))
        self._file.flush()
        os.fsync(self._file.fileno())

    def replay(self):
        pending = []
        in_block = False
        with open(self.path, encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    break  # Torn last line from a crash.
                # transaction records only count once COMMIT is reached
                if record == ["BEGIN"]:
                    in_block, pending = True, []
                elif record == ["COMMIT"]:
                    yield from pending
                    in_block, pending = False, []
                elif in_block:
                    pending.append(record)
                else:
                    yield record

    def close(self):
        self._file.close()
