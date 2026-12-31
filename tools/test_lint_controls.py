"""Failure, cancellation and launch ownership controls for hosted Lint overlap."""

from contextlib import redirect_stderr, redirect_stdout
import io
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

import lint_controls


ROOT = Path(__file__).resolve().parents[1]
PATTERNS = ("test_*verif*.py", "test_compiler_state*.py")
PROBE = '''import os
from pathlib import Path
import signal
import subprocess
import sys
import time

assert signal.getsignal(signal.SIGINT) == signal.default_int_handler
if Path(sys.argv[0]).name == "make":  # The fake make that setUp puts first on PATH.
    assert sys.argv[1:] == ["check-fast", "lint"], sys.argv
    name = "lint"
else:
    assert sys.argv[1:-1] == ["discover", "-s", "tools", "-p"], sys.argv
    pattern = sys.argv[-1]
    names = {"test_*verif*.py": "verification", "test_compiler_state*.py": "state",
             "test_*verification*.py": "verification", "test_verify_*.py": "verify"}  # (--split's halves)
    assert pattern in names, pattern
    name = names[pattern]
names = os.environ.get("LINT_SUITES", "verification,state").split(",")
root = Path.cwd()
(root / (name + ".pid")).write_text(str(os.getpid()))
if os.environ.get("LINT_BLOCK"):
    child = subprocess.Popen([sys.executable, "-c", """import sys
from pathlib import Path
import time
Path(sys.argv[1] + '.started').touch()
try:
    time.sleep(60)
except KeyboardInterrupt:
    Path(sys.argv[1] + '.signaled').touch()
""", name + ".child"])
    try:
        while not (root / (name + ".child.started")).exists():
            time.sleep(.01)
        (root / (name + ".started")).touch()
        time.sleep(60)
    except KeyboardInterrupt:
        child.wait(timeout=1)
        print(name + " canceled", flush=True)
    finally:
        if child.poll() is None:
            child.kill()
        child.wait(timeout=1)
else:
    (root / (name + ".started")).touch()
    deadline = time.monotonic() + 3
    while not all((root / (other + ".started")).exists() for other in names):
        assert time.monotonic() < deadline, "the suites did not overlap"
        time.sleep(.01)
    failed = name in os.environ.get("LINT_FAIL", "").split(",")
    if not failed:
        time.sleep(.1)  # A failing peer must not prevent this suite from finishing.
    (root / (name + ".finished")).touch()
    print(name + " complete", flush=True)
    raise SystemExit(7 if failed else 0)
'''


@unittest.skipUnless(sys.platform.startswith("linux"), "Lint runs on Linux")
class ControlTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="lint-probe-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / "unittest.py").write_text(PROBE)
        make = self.root / "bin" / "make"
        make.parent.mkdir()
        make.write_text(f"#!{sys.executable}\n" + PROBE)
        make.chmod(0o755)
        self.command = [sys.executable, str(ROOT / "tools/lint_controls.py"), *PATTERNS]
        self.with_make = [sys.executable, str(ROOT / "tools/lint_controls.py"),
                          "--make", "check-fast lint", *PATTERNS]
        self.env = dict(os.environ, PATH=f"{make.parent}{os.pathsep}{os.environ.get('PATH', '')}")

    def wait_started(self, names=("state", "verification")):
        deadline = time.monotonic() + 3
        while not all((self.root / (name + ".started")).exists() for name in names):
            self.assertLess(time.monotonic(), deadline, "the suites did not start")
            time.sleep(.01)

    def clean(self):
        for path in self.root.glob("*.*"):
            if path.name != "unittest.py":
                path.unlink()

    def assert_reaped(self):
        for path in self.root.glob("*.pid"):
            with self.assertRaises(ProcessLookupError, msg=path.name):
                os.kill(int(path.read_text()), 0)

    def test_overlap_waits_for_both_and_propagates_either_failure(self):
        for failed in ("", "state", "verification", "state,verification"):
            with self.subTest(failed=failed):
                self.clean()
                result = subprocess.run(self.command, cwd=self.root,
                                        env=dict(self.env, LINT_FAIL=failed),
                                        capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 7 if failed else 0, result.stdout + result.stderr)
                self.assertEqual(result.stdout.splitlines(), ["verification complete", "state complete"])
                self.assertEqual(len(list(self.root.glob("*.started"))), 2)
                self.assertEqual(len(list(self.root.glob("*.finished"))), 2)
                self.assert_reaped()

    def test_make_targets_overlap_both_suites_and_any_failure_fails(self):
        for failed in ("", "lint", "state", "lint,verification", "lint,verification,state"):
            with self.subTest(failed=failed):
                self.clean()
                result = subprocess.run(self.with_make, cwd=self.root,
                                        env=dict(self.env, LINT_FAIL=failed,
                                                 LINT_SUITES="lint,verification,state"),
                                        capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 7 if failed else 0, result.stdout + result.stderr)
                self.assertEqual(result.stdout.splitlines(),
                                 ["lint complete", "verification complete", "state complete"])
                self.assertEqual(len(list(self.root.glob("*.started"))), 3)
                self.assertEqual(len(list(self.root.glob("*.finished"))), 3)
                self.assert_reaped()

    def test_suite_commands_run_make_first_and_only_when_asked(self):
        unittest_command = [sys.executable, "-m", "unittest", "discover", "-s", "tools", "-p"]
        self.assertEqual(lint_controls.suite_commands(PATTERNS),
                         [unittest_command + [pattern] for pattern in PATTERNS])
        self.assertEqual(lint_controls.suite_commands(PATTERNS, ["check-fast", "lint"]),
                         [["make", "check-fast", "lint"]] + [unittest_command + [pattern] for pattern in PATTERNS])

    def test_cancellation_reaches_both_groups_and_reaps_the_suites(self):
        cases = [(signum, self.command, ("verification", "state")) for signum in (signal.SIGINT, signal.SIGTERM)]
        cases.append((signal.SIGTERM, self.with_make, ("lint", "verification", "state")))
        for signum, command, names in cases:
            with self.subTest(signal=signum, suites=names):
                self.clean()
                process = subprocess.Popen(command, cwd=self.root,
                                           env=dict(self.env, LINT_BLOCK="1"),
                                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                try:
                    self.wait_started(names)
                    process.send_signal(signum)
                    stdout, stderr = process.communicate(timeout=5)
                    self.assertEqual(process.returncode, 128 + signum, stdout + stderr)
                    self.assertEqual(stdout.splitlines(), [name + " canceled" for name in names])
                    self.assertEqual(len(list(self.root.glob("*.child.signaled"))), len(names))
                    self.assert_reaped()
                finally:
                    if process.poll() is None:
                        process.kill()
                    process.communicate(timeout=5)
                    for path in self.root.glob("*.pid"):
                        try:
                            os.killpg(int(path.read_text()), signal.SIGKILL)
                        except ProcessLookupError:
                            pass

    def test_launch_signal_is_deferred_until_child_registration_and_handlers_restore(self):
        popen = subprocess.Popen
        children = []
        previous = {signum: signal.getsignal(signum) for signum in (signal.SIGINT, signal.SIGTERM)}

        def launch(*args, **kwargs):
            child = popen(*args, **kwargs, cwd=self.root)
            children.append(child)
            os.kill(os.getpid(), signal.SIGTERM)
            return child

        with patch.object(lint_controls.subprocess, "Popen", side_effect=launch), redirect_stdout(io.StringIO()), \
                redirect_stderr(io.StringIO()):
            self.assertEqual(lint_controls.run_controls(PATTERNS), 143)
        self.assertEqual(len(children), 1)
        self.assertIsNotNone(children[0].returncode)
        self.assertEqual({signum: signal.getsignal(signum) for signum in previous}, previous)

    def test_second_launch_failure_still_reaps_the_first_suite(self):
        popen = subprocess.Popen
        children = []

        def launch(*args, **kwargs):
            if children:
                raise OSError("injected second launch failure")
            child = popen(*args, **kwargs, cwd=self.root)
            children.append(child)
            return child

        with patch.object(lint_controls.subprocess, "Popen", side_effect=launch), redirect_stdout(io.StringIO()), \
                redirect_stderr(io.StringIO()):
            with self.assertRaisesRegex(OSError, "second launch failure"):
                lint_controls.run_controls(PATTERNS)
        self.assertEqual(len(children), 1)
        self.assertIsNotNone(children[0].returncode)

    def test_repeated_signals_do_not_interrupt_kill_and_reap_of_unresponsive_suites(self):
        popen, killpg = subprocess.Popen, os.killpg
        children = []

        def launch(command, **kwargs):
            name = "state" if "state" in command[-1] else "verification"
            script = ("import signal, time; from pathlib import Path; "
                      "signal.signal(signal.SIGINT, signal.SIG_IGN); "
                      f"Path({name + '.started'!r}).touch(); time.sleep(60)")
            child = popen([sys.executable, "-c", script], **kwargs, cwd=self.root)
            children.append(child)
            if len(children) == 2:
                self.wait_started()
                os.kill(os.getpid(), signal.SIGTERM)
            return child

        def interrupt_cleanup(pid, signum):
            killpg(pid, signum)
            os.kill(os.getpid(), signal.SIGINT)

        with patch.object(lint_controls.subprocess, "Popen", side_effect=launch), \
                patch.object(lint_controls.os, "killpg", side_effect=interrupt_cleanup), \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(lint_controls.run_controls(PATTERNS), 143)
        self.assertEqual(len(children), 2)
        self.assertEqual([child.returncode for child in children], [-signal.SIGKILL] * 2)

    def test_a_split_suite_runs_as_two_processes_that_name_its_modules_each_once(self):
        split = "test_*verif*.py=test_*verification*.py,test_verify_*.py"
        tools = self.root / "tools"
        tools.mkdir()
        for name in ("test_a_verification.py", "test_verify_b.py", "test_compiler_state_c.py"):
            (tools / name).write_text("")
        command = [*self.command[:2], "--split", split, *PATTERNS]
        for failed in ("", "verify", "verification,state"):
            with self.subTest(failed=failed):
                self.clean()
                result = subprocess.run(command, cwd=self.root,
                                        env=dict(self.env, LINT_FAIL=failed, LINT_SUITES="verification,verify,state"),
                                        capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 7 if failed else 0, result.stdout + result.stderr)
                self.assertEqual(result.stdout.splitlines(),
                                 ["verification complete", "verify complete", "state complete"])
                self.assertEqual(len(list(self.root.glob("*.started"))), 3)
                self.assert_reaped()
        # (a module the suite names that neither half does, one that both do, or a half that names
        # another suite's module fails before anything starts)
        for extra, halves in (("test_verifier_d.py", "test_*verification*.py,test_verify_*.py"),
                              ("", "test_*verif*.py,test_verify_*.py"),
                              ("", "test_*verification*.py,test_*.py"),
                              ("", "test_*verification*.py")):
            with self.subTest(extra=extra, halves=halves):
                self.clean()
                if extra:
                    (tools / extra).write_text("")
                result = subprocess.run([*self.command[:2], "--split", "test_*verif*.py=" + halves, *PATTERNS],
                                        cwd=self.root, env=self.env, capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertIn("--split", result.stderr)
                self.assertEqual(list(self.root.glob("*.started")), [])
                if extra:
                    (tools / extra).unlink()
        with self.assertRaisesRegex(ValueError, "does not run"):
            lint_controls.suite_commands(PATTERNS, splits={"test_other*.py": ["a", "b"]})

    def test_more_than_two_suites_are_rejected_before_launch(self):
        for targets in ((), ("check-fast", "lint")):
            with self.subTest(targets=targets), patch.object(lint_controls.subprocess, "Popen") as launch, \
                    self.assertRaises(ValueError):
                lint_controls.run_controls([*PATTERNS, "test_extra.py"], targets)
            launch.assert_not_called()

    def task(self, number, status=0):
        # Sample how many suites and tasks are running once every peer that will overlap started.
        return (f"touch t{number}.started; sleep .2; "
                "echo $(( $(ls | grep -c '[.]started$') - $(ls | grep -c '[.]finished$') )) >> concurrency.txt; "
                f"sleep .2; touch t{number}.finished; echo 'task {number} "
                + ("failed'; exit " + str(status) if status else "complete'"))

    def test_tasks_queue_behind_the_suites_within_the_job_limit_and_keep_their_order(self):
        for failed, status in (((), 0), ((2,), 5), ((1, 3), 4)):
            with self.subTest(failed=failed):
                self.clean()
                tasks = [arg for number in (1, 2, 3)
                         for arg in ("--task", self.task(number, status if number in failed else 0))]
                result = subprocess.run([*self.command[:2], "--jobs", "2", *tasks, *PATTERNS],
                                        cwd=self.root, env=self.env, capture_output=True, text=True, timeout=20)
                self.assertEqual(result.returncode, status, result.stdout + result.stderr)
                self.assertEqual(result.stdout.splitlines(), [
                    "verification complete", "state complete",
                    *(f"task {number} " + ("failed" if number in failed else "complete") for number in (1, 2, 3))])
                running = [int(line) for line in (self.root / "concurrency.txt").read_text().split()]
                # Never more than two at once, and two tasks did overlap after both suites ended.
                self.assertEqual(len(running), 3)
                self.assertLessEqual(max(running), 2)
                self.assertEqual(running.count(2), 2)
                for number in failed:
                    self.assertIn(f"lint_controls: failed: touch t{number}.started", result.stderr)
                self.assert_reaped()

    def test_failing_suite_status_precedes_a_failing_task_and_every_task_still_runs(self):
        result = subprocess.run([*self.command[:2], "--jobs", "3", "--task", self.task(1, 5), *PATTERNS],
                                cwd=self.root, env=dict(self.env, LINT_FAIL="state"),
                                capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 7, result.stdout + result.stderr)
        self.assertEqual(result.stdout.splitlines(), ["verification complete", "state complete", "task 1 failed"])

    def test_cancellation_never_starts_queued_tasks(self):
        process = subprocess.Popen([*self.command[:2], "--jobs", "2", "--task", "touch queued.ran", *PATTERNS],
                                   cwd=self.root, env=dict(self.env, LINT_BLOCK="1"),
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            self.wait_started()
            process.send_signal(signal.SIGTERM)
            stdout, stderr = process.communicate(timeout=5)
            self.assertEqual(process.returncode, 128 + signal.SIGTERM, stdout + stderr)
            self.assertEqual(stdout.splitlines(), ["verification canceled", "state canceled"])
            self.assertFalse((self.root / "queued.ran").exists())
            self.assert_reaped()
        finally:
            if process.poll() is None:
                process.kill()
            process.communicate(timeout=5)

    def test_task_commands_follow_the_suites_and_empty_tasks_or_negative_limits_are_rejected(self):
        commands = lint_controls.suite_commands(PATTERNS, ["lint"], ["make check-recordings"])
        self.assertEqual(commands[0], ["make", "lint"])
        self.assertEqual(commands[-1], ["bash", "-e", "-c", "make check-recordings"])
        self.assertEqual(len(commands), 4)
        with patch.object(lint_controls.subprocess, "Popen") as launch:
            with self.assertRaises(ValueError):
                lint_controls.run_controls(PATTERNS, tasks=[" "])
            with self.assertRaises(ValueError):
                lint_controls.run_controls(PATTERNS, jobs=-1)
        launch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
