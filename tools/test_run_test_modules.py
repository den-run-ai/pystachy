"""Tests of run_test_modules.py, which CI's runtime controls use: which modules it runs, how many
at once, and that a failing, unimportable or missing module fails the run."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import run_test_modules

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools/run_test_modules.py"


def module(body):
    return f"import os, time\nfrom pathlib import Path\nimport unittest\n\nclass T(unittest.TestCase):\n    def test(self):\n{body}"


# (a module that records when it starts and ends, and stays for a while, to count those at once)
TIMED = module("        here = Path(__file__)\n"
               "        here.with_suffix('.start').write_text(str(time.monotonic()))\n"
               "        time.sleep(1.0)\n"
               "        here.with_suffix('.end').write_text(str(time.monotonic()))\n")


class RunTestModulesTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def write(self, name, text):
        (self.root / name).write_text(text)

    def run_tool(self, *args):
        return subprocess.run([sys.executable, str(TOOL), "--start-dir", str(self.root), *args],
                              capture_output=True, text=True, timeout=120)

    def most_at_once(self, names):
        spans = [(float((self.root / name).with_suffix(".start").read_text()),
                  float((self.root / name).with_suffix(".end").read_text())) for name in names]
        return max(sum(start <= moment < end for start, end in spans) for moment, _ in spans)

    def test_each_module_runs_once_in_name_order_and_exclusions_are_left_out(self):
        for name in ("test_b.py", "test_a.py", "test_skip.py"):
            self.write(name, module("        Path(__file__).with_suffix('.ran').write_text('x')\n"))
        self.write("helper.py", "raise SystemExit('not a test module')\n")
        done = self.run_tool("--exclude", "test_skip.py", "test_*.py", "test_a.py")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual([line for line in done.stdout.splitlines() if line.startswith("== ")],
                         ["== test_a.py: ok", "== test_b.py: ok"])
        self.assertIn("2 modules, 0 failed", done.stdout)
        self.assertEqual(sorted(path.name for path in self.root.glob("*.ran")), ["test_a.ran", "test_b.ran"])
        self.assertEqual(run_test_modules.modules(self.root, ["test_*.py", "test_a.py"], ["test_skip.py"]),
                         (["test_a.py", "test_b.py"], []))

    def test_jobs_bounds_the_modules_at_once(self):
        names = [f"test_t{index}.py" for index in range(4)]
        for name in names:
            self.write(name, TIMED)
        for jobs, most in (("1", 1), ("2", 2)):
            with self.subTest(jobs=jobs):
                done = self.run_tool("--jobs", jobs, "test_t*.py")
                self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
                self.assertEqual(self.most_at_once(names), most)
        done = self.run_tool("--jobs", "0", "test_t*.py")
        self.assertEqual(done.returncode, 2)
        self.assertEqual(run_test_modules.MAX_JOBS, 4)

    def test_a_failing_or_unimportable_module_fails_the_run_after_the_others(self):
        self.write("test_a.py", module("        self.fail('a fails')\n"))
        self.write("test_b.py", module("        Path(__file__).with_suffix('.ran').write_text('x')\n"))
        done = self.run_tool("test_*.py")
        self.assertEqual(done.returncode, 1, done.stdout)
        self.assertIn("2 modules, 1 failed: test_a.py", done.stdout)
        self.assertIn("a fails", done.stdout)
        self.assertTrue((self.root / "test_b.ran").exists())
        self.write("test_a.py", "raise ImportError('broken module')\n")
        done = self.run_tool("test_*.py")
        self.assertEqual(done.returncode, 1, done.stdout)
        self.assertIn("1 failed: test_a.py", done.stdout)

    def test_a_pattern_that_names_no_module_fails(self):
        self.write("test_a.py", module("        pass\n"))
        done = self.run_tool("test_a.py", "test_missing_*.py")
        self.assertEqual(done.returncode, 1, done.stdout)
        self.assertIn("no module matches test_missing_*.py", done.stderr)
        done = self.run_tool("--exclude", "test_a.py", "test_a.py")
        self.assertEqual(done.returncode, 1, done.stdout)
        self.assertIn("no module to run", done.stderr)


if __name__ == "__main__":
    unittest.main()
