"""Tests of tools/cpython_test_methods.py's mechanical unittest extraction."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare_cpython_methods as comparison
import cpython_test_methods as ctm
import pytest_native as pytest_runner

SOURCE = '''
import random
import unittest
from test import support
from test.support import import_helper

py_bisect = import_helper.import_fresh_module('bisect', blocked=['_bisect'])
c_bisect = import_helper.import_fresh_module('bisect', fresh=['_bisect'])
LIMIT = 3


def helper(x):
    return x * 2


def unused():
    return support.verbose


class Point:
    def __init__(self, x):
        self.x = x


class BisectMixin:
    def test_module_attribute(self):
        self.assertEqual(self.module.bisect_left([1, 2, 3], 2), 1)
        mod = self.module
        self.assertEqual(mod.bisect_right([1, 2, 3], 2), 2)


class BisectPython(BisectMixin, unittest.TestCase):
    module = py_bisect


@unittest.skipUnless(c_bisect, 'requires _bisect')
class BisectC(BisectMixin, unittest.TestCase):
    module = c_bisect


class BaseMixin:
    def setUp(self):
        self.base = self.module.bisect_left([1, 2], 2)


class MiddleMixin(BaseMixin):
    def setUp(self):
        super().setUp()
        self.middle = 2


class RegexTests(unittest.TestCase):
    def test_regex(self):
        self.assertRegex('spam and eggs', 'and')

    def test_raises_regex_mismatch(self):
        with self.assertRaisesRegex(ValueError, 'nomatch'):
            int('bad')

    def test_raises_regex_call_mismatch(self):
        self.assertRaisesRegex(ValueError, 'nomatch', int, 'bad')


class RandomTests(unittest.TestCase):
    def test_seeded(self):
        # true only when random is seeded with 0 just before the test
        self.assertEqual(round(random.random(), 6), 0.844422)


class OtherTests(unittest.TestCase):
    def test_asserts(self):
        only_in_other_tests()

    def test_other(self):
        self.assertTrue(LIMIT)


class ChainTests(MiddleMixin, unittest.TestCase):
    module = py_bisect

    def test_chain(self):
        self.assertEqual((self.base, self.middle), (1, 2))


class SampleTests(unittest.TestCase):
    def setUp(self):
        self.items = [1, 2, LIMIT]

    def test_asserts(self):
        eq = self.assertEqual
        eq(helper(2), 4)
        self.assertTrue(self.items)
        self.assertIn(2, self.items)
        self.assertIsNone(None)
        self.assertAlmostEqual(0.1 + 0.2, 0.3)
        self.assertIsInstance(Point(1), Point)
        for i in range(2):
            with self.subTest(i=i):
                self.assertLess(i, LIMIT)

    def test_raises(self):
        self.assertRaises(ZeroDivisionError, divmod, 1, 0)
        with self.assertRaises(KeyError) as cm:
            {}['missing']
        self.assertEqual(cm.exception.args, ('missing',))
        with self.assertRaisesRegex(ValueError, 'bad'):
            int('bad')

    def test_false_assertion(self):
        self.assertEqual(helper(1), 3)

    def test_nothing_raised(self):
        with self.assertRaises(ValueError):
            int('7')

    def test_fail(self):
        self.fail('reached')

    def test_warns(self):
        with self.assertWarns(DeprecationWarning):
            pass

    @support.cpython_only
    def test_implementation_detail(self):
        pass

    @unittest.skip('never')
    def test_skipped(self):
        pass


if __name__ == '__main__':
    unittest.main()
'''


FUTURE_SOURCE = '''"""A test module whose docstring and __future__ import must stay first."""
from __future__ import annotations

import unittest
from random import randrange


class FutureTests(unittest.TestCase):
    def test_regex_and_doc(self):
        self.assertRegex(__doc__, 'must stay first')

    def test_from_import_seeded(self):
        self.assertEqual(randrange(1000), 864)
'''


def run(path):
    return subprocess.run([sys.executable, "-I", str(path)], capture_output=True, text=True, timeout=60)


class ExtractTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.src = self.dir / "test_sample.py"
        self.src.write_text(SOURCE)
        self.out = self.dir / "out"
        self.tests, self.left = ctm.extract(str(self.src), str(self.out))

    def tearDown(self):
        self.tmp.cleanup()

    def program(self, name):
        return self.out / f"{name}.py"

    def test_selection(self):
        self.assertEqual(sorted(f"{c}.{m}" for c, m in self.tests), [
            "BisectPython.test_module_attribute", "ChainTests.test_chain", "OtherTests.test_asserts",
            "OtherTests.test_other", "RandomTests.test_seeded", "RegexTests.test_raises_regex_call_mismatch",
            "RegexTests.test_raises_regex_mismatch", "RegexTests.test_regex", "SampleTests.test_asserts", "SampleTests.test_fail",
            "SampleTests.test_false_assertion", "SampleTests.test_nothing_raised", "SampleTests.test_raises",
            "SampleTests.test_warns"])
        self.assertEqual(sorted(m for _, m, _ in self.left), ["test_implementation_detail", "test_skipped"])

    def test_passing_programs_run_without_unittest(self):
        for name in ("SampleTests__test_asserts", "SampleTests__test_raises", "BisectPython__test_module_attribute",
                     "ChainTests__test_chain"):
            text = self.program(name).read_text()
            self.assertNotIn("unittest", text)
            self.assertNotIn("import_helper", text)
            r = run(self.program(name))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout, f"ok {name.replace('__', '.')}\n")

    def test_assertions_are_kept(self):
        # negative controls: a false assertion and an exception that is not raised still fail
        r = run(self.program("SampleTests__test_false_assertion"))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("AssertionError", r.stderr)
        r = run(self.program("SampleTests__test_nothing_raised"))
        self.assertIn("did not raise", r.stderr)
        r = run(self.program("SampleTests__test_fail"))
        self.assertIn("AssertionError: reached", r.stderr)

    def test_regexes_are_checked(self):
        # the sample file does not import re: the programs that need it bind it
        r = run(self.program("RegexTests__test_regex"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("import re", self.program("RegexTests__test_regex").read_text())
        self.assertNotIn("import re", self.program("SampleTests__test_asserts").read_text())
        for name in ("RegexTests__test_raises_regex_mismatch", "RegexTests__test_raises_regex_call_mismatch"):
            r = run(self.program(name))
            self.assertNotEqual(r.returncode, 0, name)
            self.assertIn("AssertionError", r.stderr, name)

    def test_random_is_seeded_before_each_test(self):
        text = self.program("RandomTests__test_seeded").read_text()
        self.assertIn("    random.seed(0)\n    t = RandomTests()", text)
        self.assertNotIn("seed", self.program("SampleTests__test_asserts").read_text())
        r = run(self.program("RandomTests__test_seeded"))
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_added_imports_follow_the_docstring_and_future_imports(self):
        src = self.dir / "test_future.py"
        src.write_text(FUTURE_SOURCE)
        out = self.dir / "future"
        tests, _ = ctm.extract(str(src), str(out))
        self.assertEqual(len(tests), 2)
        for name in ("FutureTests__test_regex_and_doc", "FutureTests__test_from_import_seeded"):
            text = (out / f"{name}.py").read_text()
            self.assertTrue(text.startswith("\"\"\"A test module"), name)
            self.assertLess(text.index("from __future__"), text.index("import unittest") if "import unittest" in text
                            else text.index("import re") if "import re" in text else len(text), name)
            r = run(out / f"{name}.py")
            self.assertEqual(r.returncode, 0, f"{name}: {r.stderr}")
        self.assertIn("import random", (out / "FutureTests__test_from_import_seeded.py").read_text())

    def test_unsupported_feature_raises_instead_of_passing(self):
        r = run(self.program("SampleTests__test_warns"))
        self.assertIn("NotImplementedError", r.stderr)
        self.assertNotIn("ok ", r.stdout)

    def test_programs_keep_only_what_they_use(self):
        text = self.program("SampleTests__test_raises").read_text()
        self.assertNotIn("def test_asserts", text)
        self.assertNotIn("def unused", text)
        self.assertNotIn("class BisectC", self.program("BisectPython__test_module_attribute").read_text())
        self.assertIn("import bisect as py_bisect", self.program("BisectPython__test_module_attribute").read_text())

    def test_setup_becomes_init(self):
        text = self.program("SampleTests__test_asserts").read_text()
        self.assertIn("def __init__(self):", text)
        self.assertNotIn("t.setUp()", text)
        out = self.dir / "kept"
        ctm.extract(str(self.src), str(out), setup_init=False)
        text = (out / "SampleTests__test_asserts.py").read_text()
        self.assertIn("def setUp(self):", text)
        self.assertIn("t.setUp()", text)
        self.assertEqual(run(out / "SampleTests__test_asserts.py").returncode, 0)

    def test_combine_runs_the_selection_in_order(self):
        combined = self.dir / "combined.py"
        ctm.main(["combine", str(self.src), str(combined), "SampleTests.test_raises", "SampleTests.test_asserts",
                  "BisectPython.test_module_attribute"])
        r = run(combined)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.split("\n")[:3], ["ok SampleTests.test_raises", "ok SampleTests.test_asserts",
                                                    "ok BisectPython.test_module_attribute"])

    def test_a_test_stays_in_its_own_class(self):
        # OtherTests also has a test_asserts, which must not come along with SampleTests's
        combined = self.dir / "combined.py"
        ctm.main(["combine", str(self.src), str(combined), "SampleTests.test_asserts", "OtherTests.test_other"])
        self.assertNotIn("only_in_other_tests", combined.read_text())
        r = run(combined)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout, "ok SampleTests.test_asserts\nok OtherTests.test_other\n")

    def test_skipped_and_incomplete_methods_cannot_qualify(self):
        self.src.write_text("""
import unittest
@unittest.skip("no backend")
class Disabled(unittest.TestCase):
    def test_disabled(self):
        pass

class Child(Disabled):
    def test_child(self):
        pass

class Active(unittest.TestCase):
    def test_runtime_skip(self):
        self.skipTest("no backend")
    def test_early_exit(self):
        raise SystemExit(0)
""")
        tests, left = ctm.extract(str(self.src), str(self.out))
        self.assertEqual({(c, m) for c, m, _ in left},
                         {("Disabled", "test_disabled"), ("Child", "test_disabled"), ("Child", "test_child")})
        for c, m in tests:
            prog = str(self.program(f"{c}__{m}"))
            result = ctm.triage_one([], prog, {}, f"{c}.{m}")
            self.assertEqual(result["status"], "cpython-fail")
            self.assertIn("skipTest" if m == "test_runtime_skip" else "success marker", result["detail"])

    def test_triage_requires_matching_stderr(self):
        # Stand in for 'compiler run program' and emit the expected stdout plus a spurious warning.
        runner = [sys.executable, "-c", "import sys; print('ok A.test'); print('warning', file=sys.stderr)"]
        result = ctm.native(runner, "unused", (0, "ok A.test\n", ""), {})
        self.assertEqual(result["status"], "differs")
        self.assertIn("warning", result["detail"])

    def test_native_preserves_crlf_and_non_utf8_output(self):
        runner = [sys.executable, "-c", r"import os; os.write(1, b'\xff\r\n'); os.write(2, b'\xfe')"]
        self.assertEqual(ctm.native(runner, "unused", (0, "\udcff\r\n", "\udcfe"), {})["status"], "match")
        self.assertEqual(ctm.native(runner, "unused", (0, "\udcff\n", "\udcfe"), {})["status"], "differs")

    def test_triage_reports_files_it_cannot_read(self):
        out = self.dir / "triage.json"
        with self.assertRaises(SystemExit), open(os.devnull, "w") as null:
            stderr, sys.stderr = sys.stderr, null
            try:
                ctm.triage(["true"], 1, str(out), str(self.dir / "work"), [str(self.dir / "test_missing.py")])
            finally:
                sys.stderr = stderr
        report = json.loads(out.read_text())
        self.assertEqual(report["records"], [])
        self.assertIn("FileNotFoundError", report["errors"][str(self.dir / "test_missing.py")])

    def test_triage_selected_methods(self):
        manifest = self.dir / "methods.txt"
        manifest.write_text(f"{self.src} RandomTests.test_seeded\n{self.src} OtherTests.test_other\n")
        out = self.dir / "report.json"
        work = self.dir / "selected"
        ctm.main(["triage", "--selection", str(manifest), "--compiler", "true", str(out), str(work)])
        rows = json.loads(out.read_text())["records"]
        self.assertEqual({r["test"] for r in rows}, {"RandomTests.test_seeded", "OtherTests.test_other"})
        self.assertEqual(len(list(work.rglob("*.py"))), 2)
        self.assertTrue(all(r["status"] == "differs" for r in rows))

    def test_selection_requires_known_unique_methods(self):
        manifest = self.dir / "methods.txt"
        for rows, message in [([], "empty"), (["invalid"], "expected"),
                              (["a.py M.m", "a.py M.m"], "duplicate")]:
            manifest.write_text("\n".join(rows))
            with self.assertRaisesRegex(ValueError, message):
                ctm.read_selection(manifest)
        with self.assertRaisesRegex(ValueError, "not extracted"):
            ctm.extract(str(self.src), str(self.out), selected={("Unknown", "test_missing")})

    def test_combine_refuses_unknown_tests(self):
        with self.assertRaises(SystemExit), open(os.devnull, "w") as null:
            stderr, sys.stderr = sys.stderr, null
            try:
                ctm.main(["combine", str(self.src), str(self.dir / "x.py"), "SampleTests.test_skipped"])
            finally:
                sys.stderr = stderr


class PytestExportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.src = self.root / "upstream.py"
        self.src.write_text(SOURCE)
        self.out = self.root / "adapted"

    def export(self, selection):
        return ctm.pytest_suite(str(self.src), self.out, selection)

    def run_export(self):
        result = pytest_runner.run_module(self.out / "test_selected.py", self.out,
                                         self.root / "work", "python", [], sys.executable, 30)
        oracle = pytest_runner.oracle([self.out / "test_selected.py"], self.out,
                                     self.root / "oracle", sys.executable, 30)
        return result, oracle

    def test_exports_only_selected_methods_without_import_time_execution(self):
        selected = [("SampleTests", "test_asserts"), ("BisectPython", "test_module_attribute")]
        manifest = self.export(selected)
        self.assertEqual(manifest["selected"], ["SampleTests.test_asserts", "BisectPython.test_module_attribute"])
        self.assertIn("SampleTests.test_warns", manifest["not_selected"])
        self.assertIn(["SampleTests", "test_skipped", "skip decorator"], manifest["left_out"])
        self.assertIn(["BisectC", "test_module_attribute", "C-accelerator variant"], manifest["left_out"])
        self.assertEqual(len(manifest["source_sha256"]), 64)
        helper = self.out / "_unittest_cases.py"
        self.assertEqual(run(helper).stdout, "")
        result, oracle = self.run_export()
        self.assertEqual(result.state, "passed", result.error + result.stderr)
        self.assertEqual(len(result.cases), 2)
        self.assertEqual(pytest_runner.compare([result], oracle), [])

    def test_lifecycle_failures_stay_in_their_phases_and_cleanup_runs(self):
        self.src.write_text('''
import unittest
events = []
class TestsCall(unittest.TestCase):
    def setUp(self):
        events.append("setup")
    def test_fail(self):
        self.fail("expected")
    def tearDown(self):
        events.append("teardown")
class TestsCleanup(unittest.TestCase):
    def test_fail(self):
        self.assertEqual(events, ["setup", "teardown"])
    def tearDown(self):
        raise RuntimeError("cleanup")
class TestsSetup(unittest.TestCase):
    def setUp(self):
        raise ValueError("setup")
    def test_unused(self):
        self.fail("must not run")
    def tearDown(self):
        events.append("must not run")
class TestsAfter(unittest.TestCase):
    def test_pass(self):
        self.assertEqual(events, ["setup", "teardown"])
''')
        self.export([("TestsCall", "test_fail"), ("TestsCleanup", "test_fail"),
                     ("TestsSetup", "test_unused"), ("TestsAfter", "test_pass")])
        result, oracle = self.run_export()
        self.assertEqual(result.state, "test-failed", result.error + result.stderr)
        self.assertEqual(pytest_runner.compare([result], oracle), [])
        failures = [(e["nodeid"].split("::")[-1], e["phase"]) for e in result.events
                    if e["outcome"] in ("failed", "error")]
        self.assertEqual(failures, [("test_TestsCall__test_fail", "call"),
                                    ("test_TestsCleanup__test_fail", "teardown"),
                                    ("test_TestsSetup__test_unused", "setup")])

    def test_unknown_skipped_duplicate_and_unsupported_methods_rejected(self):
        for selection in ([("SampleTests", "missing")], [("SampleTests", "test_skipped")],
                          [("SampleTests", "test_asserts")] * 2, [("SampleTests", "test_warns")]):
            with self.subTest(selection=selection), self.assertRaises(ctm.Unsupported):
                self.export(selection)
            self.assertFalse(self.out.exists())

    def test_discarded_lifecycle_and_decorators_are_rejected(self):
        for source in (
            "def setUpModule(): pass\nclass Cases(unittest.TestCase):\n    def test_ok(self): pass\n",
            "class Cases(unittest.TestCase):\n    @classmethod\n    def setUpClass(cls): pass\n    def test_ok(self): pass\n",
            "class Cases(unittest.TestCase):\n    @support.requires\n    def test_ok(self): pass\n",
            "class Cases(unittest.TestCase):\n    def test_ok(self): self.addCleanup(print)\n",
            "class Cases(unittest.TestCase):\n    def test_ok(self): self.skipTest('reason')\n",
            "class Cases(unittest.TestCase, metaclass=type):\n    def test_ok(self): pass\n",
        ):
            self.src.write_text("import unittest\nfrom test import support\n" + source)
            with self.subTest(source=source), self.assertRaises(ctm.Unsupported):
                self.export([("Cases", "test_ok")])
            self.assertFalse(self.out.exists())

    def test_existing_output_cannot_retain_stale_cases(self):
        self.out.mkdir()
        with self.assertRaises(FileExistsError):
            self.export([("SampleTests", "test_asserts")])

    def test_custom_collection_needs_explicit_method_only_scope(self):
        self.src.write_text('''
import unittest
class Cases(unittest.TestCase):
    def test_ok(self):
        self.assertEqual(1, 1)
def load_tests(loader, tests, pattern):
    return tests
''')
        with self.assertRaisesRegex(ctm.Unsupported, "custom collection"):
            self.export([("Cases", "test_ok")])
        manifest = ctm.pytest_suite(self.src, self.out, [("Cases", "test_ok")], selected_methods_only=True)
        self.assertEqual(manifest["excluded_collection_hooks"], [
            {"name": "load_tests", "reason": "explicit method selection; custom collection is not qualified"}])
        result, oracle = self.run_export()
        self.assertEqual(result.state, "passed")
        self.assertEqual(pytest_runner.compare([result], oracle), [])

    def test_method_only_scope_still_rejects_module_lifecycle(self):
        self.src.write_text('''
import unittest
def setUpModule():
    raise RuntimeError("setup")
class Cases(unittest.TestCase):
    def test_ok(self):
        pass
''')
        with self.assertRaisesRegex(ctm.Unsupported, "setUpModule"):
            ctm.pytest_suite(self.src, self.out, [("Cases", "test_ok")], selected_methods_only=True)


class CompareReportsTests(unittest.TestCase):
    def test_compare_names_every_transition_into_and_out_of_differences(self):
        statuses = ("compile-error", "timeout", "differs", "match", "match-python-int")
        entering = {("compile-error", "differs"), ("timeout", "differs"),
                    ("match", "differs"), ("match-python-int", "differs")}
        leaving = {("differs", "compile-error"), ("differs", "timeout"),
                   ("differs", "match"), ("differs", "match-python-int")}
        identity = {"file": "Lib/test/test_collections.py", "test": "TestCounter.test_copy_subclass"}
        for old in statuses:
            for new in statuses:
                with self.subTest(before=old, after=new):
                    before = {"records": [identity | {"status": old}]}
                    after = {"records": [identity | {"status": new}]}
                    result = comparison.compare(before, after)
                    change = identity | {"before": old, "after": new}
                    self.assertEqual(result.get("newly_differing"), [change] if (old, new) in entering else [])
                    self.assertEqual(result.get("no_longer_differing"), [change] if (old, new) in leaving else [])
                    if (old, new) in {("match", "differs"), ("match-python-int", "differs")}:
                        self.assertEqual(result["no_longer_matching"], [change])
                    if (old, new) in {("differs", "compile-error"), ("differs", "timeout")}:
                        self.assertEqual(result["newly_matching"], [])
                    self.assertEqual(result["qualified"], 1)
                    self.assertEqual(result["before"], {old: 1})
                    self.assertEqual(result["after"], {new: 1})

    def test_difference_lists_keep_the_frozen_cohort_and_canonical_order(self):
        rows = [("test_z.py", "T.b", "compile-error", "differs", "ok"),
                ("test_a.py", "T.z", "timeout", "differs", "ok"),
                ("test_a.py", "T.a", "match-python-int", "differs", "ok"),
                ("test_z.py", "T.a", "differs", "compile-error", "ok"),
                ("test_a.py", "T.b", "differs", "timeout", "ok"),
                ("test_ignored.py", "T.a", "compile-error", "differs", "fail"),
                ("test_ignored.py", "T.b", "differs", "match", "fail")]
        before = {"records": [{"file": f"/old/Lib/test/{file}", "test": name, "status": old}
                              for file, name, old, _, _ in rows]}
        after = {"records": [{"file": "C:\\new\\Lib\\test\\" + file, "test": name, "status": new}
                             for file, name, _, new, _ in reversed(rows)]}
        qualification = {"records": [{"file": f"Lib/test/{file}", "test": name, "cpython": status}
                                     for file, name, _, _, status in rows]}
        result = comparison.compare(before, after, qualification)
        self.assertEqual(result["qualified"], 5)
        self.assertEqual(result.get("newly_differing"), [
            {"file": "Lib/test/test_a.py", "test": "T.a", "before": "match-python-int", "after": "differs"},
            {"file": "Lib/test/test_a.py", "test": "T.z", "before": "timeout", "after": "differs"},
            {"file": "Lib/test/test_z.py", "test": "T.b", "before": "compile-error", "after": "differs"}])
        self.assertEqual(result.get("no_longer_differing"), [
            {"file": "Lib/test/test_a.py", "test": "T.b", "before": "differs", "after": "timeout"},
            {"file": "Lib/test/test_z.py", "test": "T.a", "before": "differs", "after": "compile-error"}])
        self.assertEqual(result["newly_matching"], [])

    def test_compare_keeps_qualified_identities_and_promoting_matches(self):
        def report(prefix, statuses):
            return {"records": [{"file": prefix + "Lib/test/test_x.py", "test": method, "status": status}
                                for method, status in statuses]}
        before = report("/old/", [("A.a", "differs"), ("A.b", "match-python-int"), ("A.c", "cpython-fail")])
        after = report("/new/", [("A.b", "timeout"), ("A.a", "match"), ("A.c", "cpython-fail")])
        oracle = {"records": [{"file": "Lib/test/test_x.py", "test": method, "cpython": status}
                              for method, status in [("A.a", "ok"), ("A.b", "ok"), ("A.c", "fail")]]}
        before["records"][0]["file"] = r"C:\cpython\Lib\test\test_x.py"
        result = comparison.compare(before, after, oracle)
        self.assertEqual(result["qualified"], 2)
        self.assertEqual(result["after"], {"timeout": 1, "match": 1})
        self.assertEqual(result["newly_matching"], [{"file": "Lib/test/test_x.py", "test": "A.a", "before": "differs", "after": "match"}])
        self.assertEqual(result["no_longer_matching"][0]["test"], "A.b")
        with self.assertRaisesRegex(ValueError, "qualification differs"):
            comparison.compare(before, report("", [("A.a", "match"), ("A.c", "match")]))
        self.assertEqual(comparison.compare(before, after, {"records": oracle["records"][:1]})["qualified"], 1)
        with self.assertRaisesRegex(ValueError, "candidate lacks 1 qualified methods"):
            comparison.compare(before, report("", [("A.a", "match")]), oracle)

    def test_compare_rejects_incomplete_or_duplicate_results(self):
        row = {"file": "test_x.py", "test": "A.a", "status": "match"}
        for report, message in [({"records": [row, row]}, "duplicate"), ({"records": [row | {"status": "skipped"}]}, "unknown"),
                                ({"records": [row], "errors": {"bad.py": "failed"}}, "extraction errors"), ({"records": []}, "empty")]:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                comparison.qualified_methods(report)


class BaselineGateTests(unittest.TestCase):
    ROWS = [("test_b.py", "B.pass", "match"), ("test_a.py", "A.wide", "match-python-int"),
            ("test_a.py", "A.differs", "differs"), ("test_a.py", "A.rejected", "compile-error"),
            ("test_a.py", "A.slow", "timeout"), ("test_a.py", "A.unqualified", "cpython-fail")]

    @staticmethod
    def report(rows, prefix="/cpython/"):
        return {"records": [{"file": prefix + "Lib/test/" + file, "test": name, "status": status}
                            for file, name, status in rows]}

    def test_write_baseline_keeps_passing_and_differing_methods_in_order(self):
        text = comparison.write_baseline(self.report(self.ROWS), ["CPython method baseline", ""])
        self.assertEqual(text, "# CPython method baseline\n#\n"
                               "PASS Lib/test/test_a.py A.wide\nPASS Lib/test/test_b.py B.pass\n"
                               "DIFFERS Lib/test/test_a.py A.differs\n")
        self.assertEqual(comparison.read_baseline(text), {("Lib/test/test_a.py", "A.wide"): "PASS",
                                                          ("Lib/test/test_b.py", "B.pass"): "PASS",
                                                          ("Lib/test/test_a.py", "A.differs"): "DIFFERS"})

    def test_read_baseline_rejects_malformed_duplicate_or_empty_baselines(self):
        for text, message in [("PASS Lib/test/test_a.py\n", "line 1"), ("SKIP Lib/test/test_a.py A.a\n", "line 1"),
                              ("PASS f A.a\nDIFFERS f A.a\n", "duplicate"), ("# only\nDIFFERS f A.a\n", "no passing")]:
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, message):
                comparison.read_baseline(text)

    def test_gate_fails_on_lost_matches_and_new_differences_only(self):
        baseline = comparison.read_baseline(comparison.write_baseline(self.report(self.ROWS), []))
        self.assertTrue(comparison.gate(baseline, self.report(self.ROWS, "C:\\other\\"))["passed"])
        lost, new, gained, left = "no_longer_matching", "newly_differing", "newly_matching", "no_longer_differing"
        cases = [  # method, its new status, whether the gate passes, the lists that name the method
            ("B.pass", "match-python-int", True, ()), ("B.pass", "compile-error", False, (lost,)),
            ("B.pass", "differs", False, (lost, new)), ("B.pass", "timeout", False, (lost,)),
            ("A.differs", "differs", True, ()), ("A.differs", "match", True, (gained, left)),
            ("A.differs", "compile-error", True, (left,)), ("A.rejected", "differs", False, (new,)),
            ("A.rejected", "match", True, (gained,)), ("A.slow", "differs", False, (new,))]
        for method, status, passes, lists in cases:
            with self.subTest(method=method, status=status):
                rows = [(f, n, status if n == method else s) for f, n, s in self.ROWS]
                result = comparison.gate(baseline, self.report(rows))
                self.assertEqual(result["passed"], passes)
                for name in (lost, new, gained, left):
                    self.assertEqual([c["test"] for c in result[name]], [method] if name in lists else [], name)

    def test_unstable_methods_are_listed_but_never_gated(self):
        text = comparison.write_baseline(self.report(self.ROWS), [], unstable=[("Lib/test/test_b.py", "B.pass")])
        self.assertEqual(text, "PASS Lib/test/test_a.py A.wide\nDIFFERS Lib/test/test_a.py A.differs\n"
                               "UNSTABLE Lib/test/test_b.py B.pass\n")
        baseline = comparison.read_baseline(text)
        for status in ("match", "compile-error", "differs", "timeout"):
            with self.subTest(status=status):
                rows = [(f, n, status if n == "B.pass" else s) for f, n, s in self.ROWS]
                result = comparison.gate(baseline, self.report(rows))
                self.assertTrue(result["passed"])
                self.assertEqual([(c["test"], c["after"]) for c in result["unstable"]], [("B.pass", status)])
                for name in ("no_longer_matching", "newly_differing", "newly_matching", "no_longer_differing"):
                    self.assertEqual(result[name], [], name)
        with self.assertRaisesRegex(ValueError, "unstable methods not in the report: Lib/test/test_b.py B.gone"):
            comparison.write_baseline(self.report(self.ROWS), [], unstable=[("Lib/test/test_b.py", "B.gone")])
        with self.assertRaisesRegex(ValueError, "candidate lacks 1 qualified methods"):
            comparison.gate(baseline, self.report([r for r in self.ROWS if r[1] != "B.pass"]))

    def test_gate_requires_every_baseline_method(self):
        baseline = comparison.read_baseline(comparison.write_baseline(self.report(self.ROWS), []))
        with self.assertRaisesRegex(ValueError, "candidate lacks 1 qualified methods"):
            comparison.gate(baseline, self.report([r for r in self.ROWS if r[1] != "A.differs"]))
        with self.assertRaisesRegex(ValueError, "candidate lacks 1 qualified methods"):
            comparison.gate(baseline, self.report([r if r[1] != "B.pass" else (r[0], r[1], "cpython-fail") for r in self.ROWS]))

    def test_command_exits_3_when_the_gate_fails(self):
        tool = Path(__file__).resolve().parent / "compare_cpython_methods.py"
        with tempfile.TemporaryDirectory() as tmp:
            good, bad, baseline = (Path(tmp, name) for name in ("good.json", "bad.json", "baseline.txt"))
            good.write_text(json.dumps(self.report(self.ROWS)))
            bad.write_text(json.dumps(self.report([(f, n, "compile-error" if n == "B.pass" else s) for f, n, s in self.ROWS])))

            def run(*args):
                return subprocess.run([sys.executable, str(tool), *map(str, args)], capture_output=True, text=True)

            self.assertEqual(run("--write-baseline", baseline, good, "--header", "test").returncode, 0)
            self.assertTrue(baseline.read_text().startswith("# test\nPASS "))
            self.assertEqual(run("--baseline", baseline, good).returncode, 0)
            failed = run("--baseline", baseline, bad)
            self.assertEqual(failed.returncode, 3)
            self.assertIn("1 baseline methods no longer match", failed.stderr)
            self.assertEqual(json.loads(failed.stdout)["no_longer_matching"][0]["test"], "B.pass")
            self.assertEqual(run("--baseline", baseline, good, bad).returncode, 2)
            self.assertEqual(run("--baseline", baseline, good, "--unstable", "f", "t").returncode, 2)
            self.assertEqual(run("--write-baseline", baseline, good, "--unstable", "Lib/test/test_b.py", "B.pass").returncode, 0)
            self.assertTrue(baseline.read_text().endswith("UNSTABLE Lib/test/test_b.py B.pass\n"))
            self.assertEqual(run("--baseline", baseline, bad).returncode, 0)


if __name__ == "__main__":
    unittest.main()
