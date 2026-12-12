"""wasm/check_corpus.py: the Wasm modes' differences from CPython against wasm/known_differences.txt."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from wasm import check_corpus as C


class CheckCorpus(unittest.TestCase):
    def test_entries_cover_both_modes_unless_named(self):
        k = C.known("# comment\n\nalpha errno\nbeta #1695 wasm\n")
        self.assertEqual(k, {("alpha", "wasm"): "errno", ("alpha", "wasm-tir"): "errno", ("beta", "wasm"): "#1695"})

    def test_malformed_entries_are_rejected(self):
        for text, why in [("alpha", "expected NAME"), ("alpha errno jit", "expected NAME"),
                          ("alpha typo", "unknown reason"), ("alpha errno\nalpha gc wasm", "listed twice")]:
            with self.assertRaisesRegex(ValueError, why):
                C.known(text)

    def test_unexpected_and_now_matching(self):
        report = "FAIL alpha (wasm)\n1c1\n< x\n---\n> y\nFAIL gamma (wasm-tir)\nselected 3 cases\n4 passed, 2 failed\n"
        expected = C.known("alpha errno\nbeta gc\ndelta gc\n")
        names = {"alpha", "beta", "gamma"}
        unexpected, fixed = C.compare(expected, C.failures(report, names, C.MODES), names, C.MODES)
        self.assertEqual(unexpected, [("gamma", "wasm-tir")])
        # (delta was not run: its entry stays)
        self.assertEqual(fixed, [("alpha", "wasm-tir"), ("beta", "wasm"), ("beta", "wasm-tir")])

    def test_refusals_are_read_from_the_route_log(self):
        programs = ["tests/programs/a/" + name + ".py" for name in ("alpha", "beta", "gamma")]
        routes = ("tests/programs/a/alpha.py emitted\n"
                  "tests/programs/a/beta.py refused: generator frame or entry in @f.g.1\n"
                  "tests/programs/a/gamma.py refused: emitter refused\n")
        self.assertEqual(C.refusals(routes, programs), [
            ("tests/programs/a/beta.py", "generator frame or entry in @f.g.1"),
            ("tests/programs/a/gamma.py", "emitter refused"),
        ])
        self.assertEqual(C.refusals("tests/programs/a/alpha.py emitted\n", programs[:1]), [])

    def test_only_complete_reports_count(self):
        summary = "selected 1 cases\n2 passed, 0 failed\n"
        self.assertEqual(C.failures(summary, {"alpha"}, C.MODES, 0), {})
        for report in ("", "selected 1 cases\n", summary * 2, summary + "more\n",
                       "selected 2 cases\n2 passed, 0 failed\n",
                       "selected 1 cases\n1 passed, 0 failed\n",
                       "selected 1 cases\n1 passed, 1 failed\n",
                       "FAIL alpha (wasm)\n" + summary,
                       "FAIL alpha (wasm)\nFAIL alpha (wasm)\nselected 1 cases\n0 passed, 2 failed\n"):
            with self.subTest(report=report), self.assertRaises(ValueError):
                C.failures(report, {"alpha"}, C.MODES)
        for status in (-9, 1, 2):
            with self.subTest(status=status), self.assertRaises(ValueError):
                C.failures(summary, {"alpha"}, C.MODES, status)

    def test_harness_failures_do_not_count_as_differences(self):
        summary = "\nselected 1 cases\n0 passed, 1 failed\n"
        for line in ("FAIL tests/programs/a/alpha.py: no result (its worker died)",
                     "FAIL alpha: cannot prepare import path", "FAIL bad", "FAIL other (wasm)",
                     "FAIL alpha (wasm-tir)", "FAIL alpha (check)"):
            with self.subTest(line=line), self.assertRaises(ValueError):
                C.failures(line + summary, {"alpha"}, ["wasm"])
        report = "FAIL alpha (wasm)" + summary
        self.assertEqual(C.failures(report, {"alpha"}, ["wasm"], 1), {("alpha", "wasm"): None})
        with self.assertRaises(ValueError):
            C.failures(report, {"alpha"}, ["wasm"], 0)

    def test_syntax_check_runs_once_per_program(self):
        names = {"alpha", "syntax_beta"}
        report = "FAIL syntax_beta (check)\nselected 2 cases\n4 passed, 1 failed\n"
        failed = C.failures(report, names, C.MODES, 1)
        self.assertEqual(C.compare({}, failed, names, C.MODES), ([("syntax_beta", "check")], []))
        with self.assertRaises(ValueError):
            C.failures("selected 2 cases\n4 passed, 0 failed\n", names, C.MODES)

    def test_only_the_known_platform_rejection_excuses_a_missing_route(self):
        programs = ["tests/programs/library/platform_tests.py", "tests/programs/io/file_missing.py"]
        expected = C.known("platform_tests platform\nfile_missing errno\n")
        names = {"platform_tests", "file_missing"}
        report = ("FAIL platform_tests (wasm-tir)\n  build's stderr:\n"
                  f"{programs[0]}:16: error: module 'missing_platform_module' is not supported\n"
                  "FAIL file_missing (wasm-tir)\nselected 2 cases\n2 passed, 2 failed\n")
        failed = C.failures(report, names, C.MODES, 1)
        self.assertEqual(C.eligible(programs, C.MODES, expected, failed), programs[1:])
        self.assertCountEqual(C.eligible(programs, C.MODES, expected, {}), programs)
        for bad in (report.replace("missing_platform_module", "something_else"),
                    report.replace("selected", "  build's stderr:\ncompiler crashed\nselected")):
            with self.subTest(report=bad), self.assertRaises(ValueError):
                C.eligible(programs, C.MODES, expected, C.failures(bad, names, C.MODES, 1))

    def test_exactly_one_route_per_selected_file(self):
        emitted = "a.py emitted\n"
        for routes in ("", emitted * 2, emitted + "a.py refused: reason\n", "other.py emitted\n",
                       "a.py refused: \n", "a.py unknown\n", emitted + "garbage\n"):
            with self.subTest(routes=routes), self.assertRaises(ValueError):
                C.refusals(routes, ["a.py"])
        with self.assertRaises(ValueError):
            C.refusals(emitted, [])

    def test_replay_and_live_run(self):
        program = "tests/programs/library/lib_gc_collect.py"
        with tempfile.TemporaryDirectory() as temp:
            log, routes = Path(temp, "log"), Path(temp, "routes")
            report = "selected 1 cases\n2 passed, 0 failed\n"
            log.write_text(report)
            routes.write_text("")
            argv = ["check_corpus.py", "--log", str(log), program]
            with patch.object(sys, "argv", argv), redirect_stderr(StringIO()), self.assertRaises(SystemExit) as exc:
                C.main()
            self.assertEqual(exc.exception.code, 2)
            argv = ["check_corpus.py", "--log", str(log), "--routes", str(routes), "./" + program]
            with patch.object(sys, "argv", argv), redirect_stderr(StringIO()), redirect_stdout(StringIO()):
                self.assertEqual(C.main(), 2)
                routes.write_text(program + " emitted\n")
                self.assertEqual(C.main(), 0)
                routes.write_text(program + " refused: reason\n")
                self.assertEqual(C.main(), 1)
            run = subprocess.CompletedProcess([], 2, stdout="selected 1 cases\n1 passed, 0 failed\n")
            with (patch.object(sys, "argv", ["check_corpus.py", "--modes", "wasm", program]),
                  patch.object(subprocess, "run", return_value=run), redirect_stderr(StringIO()), redirect_stdout(StringIO())):
                self.assertEqual(C.main(), 2)
                run.returncode = 0
                self.assertEqual(C.main(), 0)

    def test_list_names_corpus_programs(self):
        expected = C.known(Path(C.KNOWN).read_text(encoding="utf-8"))
        corpus = {Path(p).stem for p in C.corpus()}
        self.assertEqual(sorted({name for name, _ in expected} - corpus), [])

    def test_shards_partition_the_programs(self):
        shards = [C.shard(f"{i}/6") for i in range(6)]
        self.assertEqual(sorted(p for s in shards for p in s), C.corpus())
        self.assertTrue(all(shards))


if __name__ == "__main__":
    unittest.main()
