"""CI coverage and failure controls for the intermittent JIT handler escapes (#1924)."""
from subprocess import CompletedProcess
import unittest

from jit_unwind_stress import check_run
from test_workflow_limits import selected_rows, workflows


class JitUnwindTests(unittest.TestCase):
    def test_verify_both_architectures_and_sample_on_pr(self):
        job = workflows()["ci.yml"]["jobs"]["verification"]
        step, = [s for s in job["steps"] if "tools/jit_unwind_stress.py" in s.get("run", "")]
        self.assertIn('--compiler build/verify/pystachy2 --rounds "$ROUNDS"', step["run"])
        self.assertEqual(step["env"]["ROUNDS"], "${{ github.event_name == 'pull_request' && '2' || '16' }}")
        self.assertNotIn("continue-on-error", step)
        for event in ("pull_request", "push", "workflow_dispatch"):
            with self.subTest(event=event):
                rows = [(r["machine"], r["group"]) for r in selected_rows(job, step["if"], event)]
                self.assertCountEqual(rows, [("x86_64", "safety-1")] if event == "pull_request" else
                                      [("x86_64", "opt-off-1"), ("aarch64", "opt-off-1")])

    def test_arm_also_runs_the_simulated_failures(self):
        job = workflows()["ci.yml"]["jobs"]["verification"]
        step, = [s for s in job["steps"] if "test_unwind_stop.py" in s.get("run", "")]
        self.assertNotIn("continue-on-error", step)
        for event in ("push", "workflow_dispatch"):
            rows = selected_rows(job, step["if"], event)
            self.assertEqual(rows, [{"machine": "aarch64", "group": "opt-off-2"}])

    def test_uncaught_exit_alone_cannot_hide_a_missed_handler_or_fallback(self):
        timing = b"pystachy-timing\tprogram.jit_runner.lljit\t0.001\npystachy-timing\tprogram.jit_codegen\t0.002\n"
        stdout = b"again: sub 10 leaky 5\n"
        error = b"ValueError: uncaught own\n"
        expected = stdout + b"[exit 1]\n"
        good = CompletedProcess([], 1, stdout, timing + error)
        self.assertEqual(check_run(good, expected, error), "")
        for bad in (CompletedProcess([], 1, b"", timing + b"Sub: sub 10 leaky 5\n"),
                    CompletedProcess([], 1, stdout, timing + b"internal error (#1924)\n" + error),
                    CompletedProcess([], 0, stdout, timing + error),
                    CompletedProcess([], 1, stdout, timing.replace(b"lljit", b"lli.removed") + error),
                    CompletedProcess([], 1, stdout, timing.splitlines(keepends=True)[0] + error),
                    CompletedProcess([], 1, stdout, error)):
            with self.subTest(result=bad):
                self.assertTrue(check_run(bad, expected, error))
