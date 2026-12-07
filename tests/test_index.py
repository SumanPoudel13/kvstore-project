import unittest

from kvstore.index import STRING, Entry, LinearMap, SortedIndex
from kvstore.parser import tokenize


class TestSortedIndex(unittest.TestCase):
    def test_last_write_wins(self):
        index = SortedIndex()
        index.put("k", Entry(STRING, "1"))
        index.put("k", Entry(STRING, "2"))
        self.assertEqual(index.get("k").value, "2")
        self.assertEqual(index.keys, ["k"])

    def test_keys_stay_sorted(self):
        index = SortedIndex()
        for key in ["m", "a", "z", "c"]:
            index.put(key, Entry(STRING, key))
        self.assertEqual(index.keys, ["a", "c", "m", "z"])

    def test_remove(self):
        index = SortedIndex()
        index.put("a", Entry(STRING, "1"))
        self.assertTrue(index.remove("a"))
        self.assertFalse(index.remove("a"))
        self.assertIsNone(index.get("a"))


class TestLinearMap(unittest.TestCase):
    def test_set_reports_new_fields(self):
        fields = LinearMap()
        self.assertTrue(fields.set("x", "1"))
        self.assertFalse(fields.set("x", "2"))
        self.assertEqual(fields.get("x"), "2")
        self.assertIsNone(fields.get("y"))


class TestTokenize(unittest.TestCase):
    def test_plain_and_quoted_words(self):
        self.assertEqual(tokenize('SET a "b c"'), ["SET", "a", "b c"])
        self.assertEqual(tokenize('RANGE "" z'), ["RANGE", "", "z"])
        self.assertEqual(tokenize("  GET   key  "), ["GET", "key"])


if __name__ == "__main__":
    unittest.main()
