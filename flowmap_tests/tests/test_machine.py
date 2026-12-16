"""What differs between Linux and Windows (src/flowmap_tests/machine.py): the lock, a page's address, the saved paths."""

import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "flowmap_tests"))
import flowmap  # noqa: E402
import machine  # noqa: E402


class Lock(unittest.TestCase):
    def test_a_second_process_waits_for_the_lock(self):
        with tempfile.TemporaryDirectory(prefix="flowmap-lock-") as folder:
            path = os.path.join(folder, ".lock")
            ask = (f"import sys; sys.path.insert(0, {os.path.dirname(machine.__file__)!r}); import machine\n"
                   f"with open({path!r}, 'w') as f:\n    machine.lock(f, wait=sys.argv[1] == 'wait')\n    print('got it')")
            with open(path, "w") as f:
                machine.lock(f)
                r = subprocess.run([sys.executable, "-c", ask, "now"], capture_output=True, encoding="utf-8")
                self.assertIn("BlockingIOError", r.stderr)
                waiting = subprocess.Popen([sys.executable, "-c", ask, "wait"], stdout=subprocess.PIPE, encoding="utf-8")
                with self.assertRaises(subprocess.TimeoutExpired):
                    waiting.wait(1)
            self.assertEqual(waiting.communicate(timeout=10)[0].strip(), "got it")


class Paths(unittest.TestCase):
    def test_compiled_files_stay_under_build(self):
        # a full path joined as it is would point at the folder itself on Windows (C:\...), and the cleanup deletes it
        kept = flowmap.compiled(os.path.abspath("exports/abc1234"))
        self.assertFalse(os.path.isabs(kept))
        self.assertTrue(machine.posix(kept).startswith("build/pyc/"))


if __name__ == "__main__":
    unittest.main()
