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
        with open(self.path, encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    break  # Torn last line from a crash.

    def close(self):
        self._file.close()