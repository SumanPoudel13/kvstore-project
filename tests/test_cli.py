import os
import subprocess
import sys
import tempfile
import unittest

MAIN = os.path.join(os.path.dirname(os.path.dirname(__file__)), "main.py")


def run_program(commands, cwd):
    result = subprocess.run(
        [sys.executable, MAIN],
        input=commands,
        capture_output=True,
        text=True,
        cwd=cwd,
        timeout=10,
    )
    return result.stdout.splitlines()


class TestCommandLine(unittest.TestCase):
    def test_persistence_across_restarts(self):
        with tempfile.TemporaryDirectory() as folder:
            first = run_program("SET a 1\nSET a 2\nEXIT\n", folder)
            self.assertEqual(first, ["OK", "OK"])
            self.assertTrue(os.path.exists(os.path.join(folder, "data.db")))
            second = run_program("GET a\nGET b\nEXIT\n", folder)
            self.assertEqual(second, ["2", ""])


if __name__ == "__main__":
    unittest.main()
