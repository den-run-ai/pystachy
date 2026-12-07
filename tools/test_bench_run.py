"""The quick benchmark table must never accept failed or mismatching work."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
FAKE_TOOL = '''import os
from pathlib import Path
import shlex
import sys

kind, *args = sys.argv[1:]
source = Path(args[1] if kind == "compiler" else args[0])
phase = ("warmup" if source.name == "warm.py" else "jit") if kind == "compiler" and args[0] == "run" else kind
if kind == "compiler" and args[0] == "build":
    phase = "build"
with open(os.environ["BENCH_LOG"], "a") as log:
    log.write(phase + " " + source.name + "\\n")
if os.environ.get("PYSTACHY_PROGRAM_CACHE") != "0":
    sys.exit(99)
selected = source.name == os.environ.get("BENCH_TARGET", "work.py") or phase == "warmup"
if phase == "build":
    if selected and os.environ.get("BENCH_FAIL_PHASE") == phase:
        sys.exit(17)
    mode = os.environ.get("BENCH_BUILD_MODE", "") if selected else ""
    output = Path(args[3])
    if mode != "missing":
        output.write_text("#!/bin/sh\\nexec " + " ".join(shlex.quote(v) for v in
                          (sys.executable, __file__, "aot", str(source))) + "\\n")
        output.chmod(0o600 if mode == "not-executable" else 0o700)
    sys.exit(0)
stdout, stderr = "result\\n", "notice\\n"
if selected and os.environ.get("BENCH_CHANGE_PHASE") == phase:
    change = os.environ["BENCH_CHANGE"]
    if change == "stdout":
        stdout = "wrong\\n"
    elif change == "stderr":
        stderr = "wrong\\n"
    elif change == "streams":
        stdout, stderr = "", stdout + stderr
sys.stdout.write(stdout)
sys.stdout.flush()
sys.stderr.write(stderr)
if selected and os.environ.get("BENCH_FAIL_PHASE") == phase:
    sys.exit(17)
'''


class BenchmarkGateTests(unittest.TestCase):
    def run_driver(self, *, programs=("work",), **settings):
        with tempfile.TemporaryDirectory(prefix="pystachy-bench-control-") as tmp:
            root = Path(tmp)
            bench = root / "bench"
            bench.mkdir()
            shutil.copy2(ROOT / "bench/run.sh", bench / "run.sh")
            for name in programs:
                (bench / f"{name}.py").write_text("print('result')\n")
            tool = root / "fake.py"
            tool.write_text(FAKE_TOOL)
            log = root / "calls"
            env = dict(os.environ, PY=f"{sys.executable} {tool} cpython",
                       PYS=f"{sys.executable} {tool} compiler", BENCH_LOG=str(log),
                       PYSTACHY_PROGRAM_CACHE="1", **settings)
            result = subprocess.run(["sh", str(bench / "run.sh")], cwd=root,
                                    env=env, capture_output=True, text=True, timeout=10)
            calls = log.read_text().splitlines() if log.exists() else []
            return result, calls

    def assert_no_row(self, result, name="work"):
        self.assertFalse(any(line.startswith(name + " ") for line in result.stdout.splitlines()),
                         result.stdout)

    def test_success_keeps_columns_and_checks_each_execution_mode(self):
        result, calls = self.run_driver()
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = [line.split() for line in result.stdout.splitlines()]
        self.assertEqual(rows[0], ["bench", "cpython", "jit", "aot", "speedup"])
        self.assertEqual(len(rows), 2, result.stdout)
        self.assertEqual(rows[1][0], "work")
        self.assertEqual(len(rows[1]), 5)
        self.assertEqual(calls, ["warmup warm.py", "cpython work.py", "jit work.py",
                                 "build work.py", "aot work.py"])

    def test_failed_commands_cannot_earn_a_row_even_with_matching_output(self):
        for phase in ("warmup", "cpython", "jit", "build", "aot"):
            with self.subTest(phase=phase):
                result, calls = self.run_driver(BENCH_FAIL_PHASE=phase)
                self.assertEqual(result.returncode, 17, result.stdout + result.stderr)
                self.assert_no_row(result)
                self.assertEqual(calls[-1].split()[0], phase)
                self.assertIn("failed", result.stderr.lower())

    def test_mismatches_fail_each_stream_in_each_native_mode(self):
        for phase in ("jit", "aot"):
            for stream in ("stdout", "stderr"):
                with self.subTest(phase=phase, stream=stream):
                    result, _ = self.run_driver(BENCH_CHANGE_PHASE=phase, BENCH_CHANGE=stream)
                    self.assertNotEqual(result.returncode, 0, result.stdout)
                    self.assert_no_row(result)
                    self.assertIn(stream + " differs", result.stderr)

    def test_combined_output_cannot_hide_a_stream_mismatch(self):
        for phase in ("jit", "aot"):
            with self.subTest(phase=phase):
                result, _ = self.run_driver(BENCH_CHANGE_PHASE=phase, BENCH_CHANGE="streams")
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assert_no_row(result)
                self.assertIn("stdout differs", result.stderr)

    def test_successful_build_must_produce_an_executable(self):
        for mode in ("missing", "not-executable"):
            with self.subTest(mode=mode):
                result, calls = self.run_driver(BENCH_BUILD_MODE=mode)
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assert_no_row(result)
                self.assertEqual(calls[-1], "build work.py")
                self.assertIn("executable", result.stderr)

    def test_previous_executable_cannot_satisfy_a_later_build(self):
        result, calls = self.run_driver(programs=("first", "second"),
                                        BENCH_TARGET="second.py", BENCH_BUILD_MODE="missing")
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertTrue(any(line.startswith("first ") for line in result.stdout.splitlines()))
        self.assert_no_row(result, "second")
        self.assertEqual(calls.count("aot first.py"), 1)
        self.assertEqual(calls[-1], "build second.py")


if __name__ == "__main__":
    unittest.main()
