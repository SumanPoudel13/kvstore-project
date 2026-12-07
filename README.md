# Simple Key-Value Store

Suman Poudel (sp3885), CSCE 4350

A persistent key-value store in Python. Commands are read from standard input and
results are printed to standard output. Every write is appended to `data.db`, and
the log is replayed on startup to rebuild the data.

## Run

```
python main.py
```

## Commands

SET, GET, DEL, EXISTS, MSET, MGET, EXPIRE, TTL, RANGE, BEGIN, COMMIT, ABORT,
HSET, HGET, HGETALL, LPUSH, RPUSH, LRANGE, INCR, DECR, FLUSHDB, EXIT

- A missing key prints an empty line.
- RANGE, HGETALL and LRANGE end with `END`.
- TTL prints -1 for no expiry and -2 for a missing key.

## Files

- `main.py`: reads commands and prints results
- `kvstore/parser.py`: splits a line into words
- `kvstore/index.py`: sorted key index and hash field storage
- `kvstore/storage.py`: append-only log in `data.db`
- `kvstore/database.py`: command handling, expiration and transactions

## Tests

```
python -m unittest discover -s tests -v
```