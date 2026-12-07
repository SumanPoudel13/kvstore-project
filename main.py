import sys

from kvstore.database import Database
from kvstore.parser import tokenize


def run(stdin, stdout, db):
    for line in stdin:
        words = tokenize(line)
        if not words:
            continue
        if words[0].upper() in ("EXIT", "QUIT"):
            break
        for reply in db.execute(words):
            stdout.write(reply + "\n")
        stdout.flush()


def main():
    db = Database()
    try:
        run(sys.stdin, sys.stdout, db)
    finally:
        db.close()


if __name__ == "__main__":
    main()
