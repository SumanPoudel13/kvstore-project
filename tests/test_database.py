import os
import tempfile
import unittest

from kvstore.database import Database
from kvstore.parser import tokenize


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


class DatabaseTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "data.db")
        self.clock = FakeClock()
        self.db = Database(self.path, clock=self.clock)

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def run_cmd(self, line):
        return self.db.execute(tokenize(line))

    def restart(self):
        self.db.close()
        self.db = Database(self.path, clock=self.clock)


class TestBasics(DatabaseTestCase):
    def test_data_file_created(self):
        self.run_cmd("SET a 1")
        self.assertTrue(os.path.exists(self.path))

    def test_set_get_and_overwrite(self):
        self.assertEqual(self.run_cmd("SET name Ada"), ["OK"])
        self.assertEqual(self.run_cmd("GET name"), ["Ada"])
        self.run_cmd("SET name Grace")
        self.assertEqual(self.run_cmd("GET name"), ["Grace"])

    def test_missing_get_is_empty_line(self):
        self.assertEqual(self.run_cmd("GET nothing"), [""])

    def test_quoted_value_with_spaces(self):
        self.run_cmd('SET msg "hello world"')
        self.assertEqual(self.run_cmd("GET msg"), ["hello world"])

    def test_del_and_exists(self):
        self.run_cmd("SET a 1")
        self.assertEqual(self.run_cmd("EXISTS a"), ["1"])
        self.assertEqual(self.run_cmd("DEL a"), ["1"])
        self.assertEqual(self.run_cmd("DEL a"), ["0"])
        self.assertEqual(self.run_cmd("EXISTS a"), ["0"])

    def test_mset_mget(self):
        self.assertEqual(self.run_cmd("MSET a 1 b 2"), ["OK"])
        self.assertEqual(self.run_cmd("MGET a b c"), ["1", "2", ""])

    def test_unknown_command(self):
        self.assertTrue(self.run_cmd("NOPE")[0].startswith("ERR"))


class TestExpiration(DatabaseTestCase):
    def test_ttl_values(self):
        self.run_cmd("SET a 1")
        self.assertEqual(self.run_cmd("TTL a"), ["-1"])
        self.assertEqual(self.run_cmd("TTL missing"), ["-2"])
        self.assertEqual(self.run_cmd("EXPIRE a 10"), ["1"])
        self.assertEqual(self.run_cmd("TTL a"), ["10"])
        self.assertEqual(self.run_cmd("EXPIRE missing 10"), ["0"])

    def test_key_expires_lazily(self):
        self.run_cmd("SET a 1")
        self.run_cmd("EXPIRE a 2")
        self.clock.now += 3
        self.assertEqual(self.run_cmd("GET a"), [""])
        self.assertEqual(self.run_cmd("TTL a"), ["-2"])

    def test_expiry_survives_restart(self):
        self.run_cmd("SET a 1")
        self.run_cmd("EXPIRE a 5")
        self.restart()
        self.clock.now += 6
        self.assertEqual(self.run_cmd("GET a"), [""])


class TestRange(DatabaseTestCase):
    def test_range_is_inclusive_and_sorted(self):
        self.run_cmd("MSET c 3 a 1 b 2 d 4")
        self.assertEqual(self.run_cmd("RANGE b c"), ["b", "c", "END"])
        self.assertEqual(self.run_cmd('RANGE "" ""'), ["a", "b", "c", "d", "END"])


class TestTransactions(DatabaseTestCase):
    def test_commit_persists(self):
        self.run_cmd("BEGIN")
        self.run_cmd("SET a 1")
        self.assertEqual(self.run_cmd("COMMIT"), ["OK"])
        self.restart()
        self.assertEqual(self.run_cmd("GET a"), ["1"])

    def test_abort_rolls_back(self):
        self.run_cmd("SET a old")
        self.run_cmd("BEGIN")
        self.run_cmd("SET a new")
        self.assertEqual(self.run_cmd("GET a"), ["new"])
        self.assertEqual(self.run_cmd("ABORT"), ["OK"])
        self.assertEqual(self.run_cmd("GET a"), ["old"])

    def test_uncommitted_work_is_lost_on_restart(self):
        self.run_cmd("BEGIN")
        self.run_cmd("SET a 1")
        self.restart()
        self.assertEqual(self.run_cmd("GET a"), [""])

    def test_commit_without_begin_is_error(self):
        self.assertTrue(self.run_cmd("COMMIT")[0].startswith("ERR"))


class TestHashesListsCounters(DatabaseTestCase):
    def test_hashes(self):
        self.assertEqual(self.run_cmd("HSET user name Ada"), ["1"])
        self.assertEqual(self.run_cmd("HSET user name Grace"), ["0"])
        self.run_cmd("HSET user lang Python")
        self.assertEqual(self.run_cmd("HGET user name"), ["Grace"])
        self.assertEqual(
            self.run_cmd("HGETALL user"), ["name Grace", "lang Python", "END"]
        )

    def test_lists(self):
        self.assertEqual(self.run_cmd("RPUSH l b"), ["1"])
        self.assertEqual(self.run_cmd("LPUSH l a"), ["2"])
        self.run_cmd("RPUSH l c")
        self.assertEqual(self.run_cmd("LRANGE l 0 -1"), ["a", "b", "c", "END"])
        self.assertEqual(self.run_cmd("LRANGE l 1 1"), ["b", "END"])

    def test_counters(self):
        self.assertEqual(self.run_cmd("INCR n"), ["1"])
        self.assertEqual(self.run_cmd("INCR n"), ["2"])
        self.assertEqual(self.run_cmd("DECR n"), ["1"])
        self.run_cmd("SET word hi")
        self.assertTrue(self.run_cmd("INCR word")[0].startswith("ERR"))

    def test_wrong_type(self):
        self.run_cmd("HSET h f v")
        self.assertTrue(self.run_cmd("GET h")[0].startswith("WRONGTYPE"))


class TestPersistence(DatabaseTestCase):
    def test_everything_survives_restart(self):
        self.run_cmd("SET a 1")
        self.run_cmd("SET a 2")
        self.run_cmd("HSET h f v")
        self.run_cmd("RPUSH l x")
        self.run_cmd("INCR n")
        self.restart()
        self.assertEqual(self.run_cmd("GET a"), ["2"])
        self.assertEqual(self.run_cmd("HGET h f"), ["v"])
        self.assertEqual(self.run_cmd("LRANGE l 0 -1"), ["x", "END"])
        self.assertEqual(self.run_cmd("GET n"), ["1"])

    def test_flushdb(self):
        self.run_cmd("MSET a 1 b 2")
        self.assertEqual(self.run_cmd("FLUSHDB"), ["OK"])
        self.restart()
        self.assertEqual(self.run_cmd('RANGE "" ""'), ["END"])


if __name__ == "__main__":
    unittest.main()
