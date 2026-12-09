"""A class hierarchy that code reachable by name uses is admitted before any function compiles (#1804).

An imported subclass of a class template is deferred until the program uses it
(program.py, request_hierarchy). Where the program's reachable code names it, the
declarations are prepared again with its hierarchy before any function body is compiled
(admit_named_hierarchies), instead of compiling the program again from that first use. A
subclass that is only imported, named as a base or named in code nothing reaches stays
deferred, so its members never become dispatch targets. Admission runs again in place, in
the same attempt (gen_admit_program), unless the attempt started with facts inferred from code:
then the program is compiled again, as before.
"""
import sys
import io
from contextlib import redirect_stderr
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.pystachy_compiler import driver, diagnostics  # noqa: E402

HIERLIB = """from typing import Iterable


class Total:
    def __init__(self, values: Iterable[int]) -> None:
        self.total: int = sum(values)

    def score(self) -> int:
        return self.total


class Bonus(Total):
    def __init__(self, values: Iterable[int], bonus: int) -> None:
        super().__init__(values)
        self.bonus: int = bonus

    def score(self) -> int:
        return self.total + self.bonus


class Invalid(Total):
    def score(self) -> int:
        return self.missing


class InvalidChild(Invalid):
    pass


def make_invalid() -> int:
    return Invalid([1]).score()
"""

# (a module that imports Invalid and names it in a function nothing calls)
HIERUSER = """from hierlib import Invalid


def unused_helper(value: int) -> int:
    return Invalid([value]).score()


class Dormant:
    def __init__(self, value: int) -> None:
        self.value: int = unused_helper(value)
"""


class HierarchyAdmissionTests(unittest.TestCase):
    def compile(self, source, lib=HIERLIB):
        # every attempt's Gen, and the stage each one ended in
        generators = []
        original = driver.Gen

        def make_generator():
            generator = original()
            generators.append(generator)
            return generator

        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "hierlib.py").write_text(lib)
            Path(tmp, "hieruser.py").write_text(HIERUSER)
            with patch.object(driver, "Gen", make_generator):
                ir = driver.compile_program("hierarchy_probe.py", source, [tmp, str(ROOT / "lib")], "")
        return ir, generators

    def test_a_named_subclass_is_admitted_before_any_body_compiles(self):
        source = ("from hierlib import Total, Bonus\n\n\ndef show(x: Total) -> int:\n    return x.score()\n\n\n"
                  "print(show(Total([1])), show(Bonus((2,), 3)))\n")
        _, generators = self.compile(source)
        # (admission ran again in place, before any function was compiled: one attempt)
        self.assertEqual(len(generators), 1)
        self.assertTrue(generators[0].admitted_here)
        self.assertEqual(generators[0].pipeline.history.count("discover"), 1)
        self.assertIn("hierlib$Bonus", generators[-1].hierarchies)
        self.assertNotIn("hierlib$Invalid", generators[-1].hierarchies)

    def test_an_attempt_with_inferred_facts_admits_in_the_next_one(self):
        # (where an attempt started with joins, declines or narrowings, which the next attempt
        # forgets, admission does not run again in place: the program is compiled again)
        source = ("from hierlib import Total, Bonus\n\n\ndef show(x: Total) -> int:\n    return x.score()\n\n\n"
                  "print(show(Total([1])), show(Bonus((2,), 3)))\n")
        original = driver.attempt_gen

        def inferred(facts, dirs, ext):
            g = original(facts, dirs, ext)
            g.uninferred = False
            return g

        with patch.object(driver, "attempt_gen", inferred):
            _, generators = self.compile(source)
        self.assertEqual(len(generators), 2)
        # (the first attempt ended while preparing declarations: no function was compiled)
        self.assertEqual(generators[0].pipeline.active, "prepare")
        self.assertNotIn("discover", generators[0].pipeline.history)
        self.assertFalse(generators[-1].admitted_here)
        self.assertIn("hierlib$Bonus", generators[-1].hierarchies)
        self.assertNotIn("hierlib$Invalid", generators[-1].hierarchies)

    def test_imported_base_listed_and_unreached_subclasses_stay_deferred(self):
        # Invalid is imported by hieruser, named as InvalidChild's base and named in functions
        # of imported modules that nothing calls: none of these uses an object of it, and its
        # score() would not compile
        source = ("import hieruser\nfrom hierlib import Total, Bonus\n\n"
                  "print(Bonus((2,), 3).score(), Total([4]).score())\n")
        ir, generators = self.compile(source)
        self.assertTrue(ir)
        self.assertIn("hierlib$Bonus", generators[-1].hierarchies)
        self.assertNotIn("hierlib$Invalid", generators[-1].hierarchies)
        self.assertNotIn("hierlib$InvalidChild", generators[-1].hierarchies)

    def test_naming_a_class_compiles_none_of_its_methods(self):
        # Dormant becomes an Any value: its constructor adapter may decline, and nothing
        # constructs it, so the Invalid that its __init__ would make is not admitted
        source = ("# pystachy: dynamic-any\nfrom typing import Any\nimport hieruser\nfrom hierlib import Total, Bonus\n\n"
                  "dormant: Any = hieruser.Dormant\nprint(Bonus((2,), 3).score(), Total([4]).score())\n")
        ir, generators = self.compile(source)
        self.assertTrue(ir)
        self.assertNotIn("hierlib$Invalid", generators[-1].hierarchies)

    def test_unused_nested_functions_and_lambdas_admit_nothing(self):
        # (a called function's nested function and lambda run only where called: what their
        # bodies name is not reached, so Invalid, whose score() would not compile, stays deferred)
        for inner in ("    def inner() -> int:\n        return Invalid([1]).score()\n",
                      "    f = lambda: Invalid([1]).score()\n"):
            with self.subTest(inner=inner):
                source = ("from hierlib import Total, Invalid\n\n\ndef run() -> int:\n" + inner + "    return 2\n\n\n"
                          "print(run(), Total([2]).score())\n")
                ir, generators = self.compile(source)
                self.assertTrue(ir)
                self.assertNotIn("hierlib$Invalid", generators[-1].hierarchies)

    def test_a_function_only_boxed_in_any_admits_nothing(self):
        # (f's adapter may decline without compiling make_invalid's body: naming a function
        # reaches no code, so Invalid, whose score() would not compile, stays deferred)
        source = ("# pystachy: dynamic-any\nfrom typing import Any\nfrom hierlib import Total, make_invalid\n\n"
                  "f: Any = make_invalid\nprint(Total([2]).score())\n")
        ir, generators = self.compile(source)
        self.assertTrue(ir)
        self.assertNotIn("hierlib$Invalid", generators[-1].hierarchies)

    def test_a_called_function_admits_what_its_body_names(self):
        # (a direct call by name reaches the callee's body, and a call there reaches its callee)
        source = ("from hierlib import Total, Bonus\n\n\ndef make() -> int:\n    return Bonus([1], 2).score()\n\n\n"
                  "def run() -> int:\n    return make()\n\n\nprint(run(), Total([2]).score())\n")
        _, generators = self.compile(source)
        self.assertEqual(len(generators), 1)
        self.assertTrue(generators[0].admitted_here)
        self.assertIn("hierlib$Bonus", generators[-1].hierarchies)

    def test_a_branch_the_static_types_may_decide_admits_nothing(self):
        # (gen_stmt_main compiles only the branch that a static test, such as isinstance(x, str)
        # for an int x, takes, so Invalid's use is never compiled, and in a template's function
        # nor is code after such a test, whose branch returns)
        for fn in ["def run(x: int) -> int:\n    if isinstance(x, str):\n        return Invalid([1]).score()\n    return 2\n",
                   "def run(x):\n    if isinstance(x, int):\n        return 2\n    return Invalid([1]).score()\n",
                   "def run(x: int) -> int:\n    return Invalid([1]).score() if isinstance(x, str) else 2\n",
                   "def run(x: int) -> int:\n    return int(isinstance(x, str) and Invalid([1]).score() > 0) + 2\n",
                   "def run(x: int) -> int:\n    z = None and Invalid([1]).score()\n    return 2\n"]:
            with self.subTest(fn=fn):
                source = "from hierlib import Total, Invalid\n\n\n" + fn + "\n\nprint(run(1), Total([2]).score())\n"
                ir, generators = self.compile(source)
                self.assertTrue(ir)
                self.assertNotIn("hierlib$Invalid", generators[-1].hierarchies)

    def test_admissions_whose_code_never_compiles_are_dropped(self):
        # (the body of a loop over () or an empty *args is not
        # compiled; the scan reads it, and the attempt with Invalid admitted fails on its
        # dispatch, so the program is compiled again from the start without the admissions)
        for fn in ["def run() -> int:\n    for x in ():\n        print(Invalid([1]).score())\n    return 2\n",
                   "def run(*args: int) -> int:\n    for x in args:\n        print(Invalid([x]).score())\n    return 2\n"]:
            with self.subTest(fn=fn):
                source = "from hierlib import Total, Invalid\n\n\n" + fn + "\n\nprint(run(), Total([2]).score())\n"
                ir, generators = self.compile(source)
                self.assertTrue(ir)
                self.assertTrue(generators[-1].noadmit)
                self.assertNotIn("hierlib$Invalid", generators[-1].hierarchies)

    def test_admissions_that_make_an_any_adapter_decline_are_dropped(self):
        # (with Invalid admitted, Total.__len__'s score() dispatches to Invalid.score, which does
        # not compile, so len() through Any declines; main never admits Invalid, and len works)
        lib = HIERLIB.replace("    def score(self) -> int:\n        return self.total\n",
                              "    def score(self) -> int:\n        return self.total\n\n"
                              "    def __len__(self) -> int:\n        return self.score()\n", 1)
        source = ("# pystachy: dynamic-any\nfrom typing import Any\nfrom hierlib import Total, Invalid\n\n\n"
                  "def run() -> int:\n    for x in ():\n        print(Invalid([1]).score())\n    return 2\n\n\n"
                  "a: Any = Total([2])\nprint(run(), len(a))\n")
        ir, generators = self.compile(source, lib)
        self.assertTrue(ir)
        self.assertTrue(generators[-1].noadmit)
        self.assertNotIn("hierlib$Invalid", generators[-1].hierarchies)
        self.assertNotIn("protocol:hierlib$Total.__len__", generators[-1].xnot)

    def test_an_error_after_admitting_is_reported_without_the_admissions(self):
        # (a real error ends the trial too: the attempt without admissions reports it)
        source = ("from hierlib import Total, Bonus\n\n\ndef run() -> int:\n    return Bonus([1], 2).score()\n\n\n"
                  "print(run(), Total([2]).score(), undefined_name)\n")
        stderr = io.StringIO()
        with redirect_stderr(stderr), self.assertRaises(SystemExit):
            self.compile(source)
        self.assertEqual(stderr.getvalue().count("error:"), 1)
        self.assertIn("undefined_name", stderr.getvalue())

    def test_a_declaration_error_after_admitting_in_place_ends_the_trial(self):
        # (the error comes while declaring, after admission ran again in place in the same
        # attempt: that attempt is the trial, and the attempt without admissions reports it)
        source = ("from hierlib import Total, Bonus\n\n\nclass Holder:\n    def m() -> int:\n        return 1\n\n\n"
                  "print(Bonus([1], 2).score(), Total([2]).score())\n")
        generators = []
        original = driver.Gen

        def make_generator():
            generator = original()
            generators.append(generator)
            return generator

        stderr = io.StringIO()
        with redirect_stderr(stderr), self.assertRaises(SystemExit), patch.object(driver, "Gen", make_generator):
            self.compile(source)
        self.assertEqual([(g.admitted_here, g.noadmit, g.pipeline.active) for g in generators],
                         [(True, False, "prepare"), (False, True, "prepare")])
        self.assertEqual(stderr.getvalue().count("error:"), 1)
        self.assertIn("must take self as its first parameter", stderr.getvalue())

    def test_code_before_a_static_test_still_admits(self):
        source = ("from hierlib import Total, Bonus, Invalid\n\n\ndef run(x: int) -> int:\n"
                  "    b = Bonus([1], 2).score()\n    if isinstance(x, str):\n        return Invalid([1]).score()\n"
                  "    return b\n\n\nprint(run(1), Total([2]).score())\n")
        ir, generators = self.compile(source)
        self.assertTrue(ir)
        self.assertEqual(len(generators), 1)
        self.assertTrue(generators[0].admitted_here)
        self.assertIn("hierlib$Bonus", generators[-1].hierarchies)
        self.assertNotIn("hierlib$Invalid", generators[-1].hierarchies)

    def test_code_after_a_static_test_that_stays_in_its_block_admits(self):
        # (bm_pathlib's main tests len(sys.argv) > 2 before its call: only the branch the static
        # types take compiles, but where neither branch leaves the block, code after it compiles
        # either way. Where one may leave it, that code is not read and is admitted at its use)
        for main, stays in (("if len(sys.argv) > 2:\n    print(1)\nprint(run())\n", True),
                            ("def go(n):\n    if len(sys.argv) > 2:\n        print(n)\n    return run()\n\n\n"
                             "print(go(1))\n", True),
                            ("if len(sys.argv) > 2:\n    raise SystemExit(2)\nprint(run())\n", False)):
            with self.subTest(main=main):
                source = ("import sys\nfrom hierlib import Total, Bonus\n\n\ndef run() -> int:\n"
                          "    return Bonus([1], 2).score()\n\n\n" + main + "print(Total([2]).score())\n")
                ir, generators = self.compile(source)
                self.assertTrue(ir)
                self.assertEqual((len(generators), generators[0].admitted_here), (1, True) if stays else (2, False))
                self.assertIn("hierlib$Bonus", generators[-1].hierarchies)

    def test_a_called_nested_function_still_admits_at_its_use(self):
        # (the scan skips nested bodies; the first use requests the hierarchy as before)
        source = ("from hierlib import Total, Bonus\n\n\ndef run() -> int:\n    def inner() -> int:\n"
                  "        return Bonus([1], 2).score()\n    return inner()\n\n\nprint(run(), Total([2]).score())\n")
        ir, generators = self.compile(source)
        self.assertTrue(ir)
        self.assertIn("hierlib$Bonus", generators[-1].hierarchies)

    def test_a_use_the_scan_misses_still_requests_its_hierarchy(self):
        # Without the scan, the first use requests the hierarchy while compiling, as before
        def no_scan(self, mods):
            return None

        source = "from hierlib import Bonus\nprint(Bonus((2,), 3).score())\n"
        with patch.object(driver.Gen, "admit_named_hierarchies", no_scan):
            _, generators = self.compile(source)
        self.assertEqual(len(generators), 2)
        self.assertNotEqual(generators[0].pipeline.active, "prepare")
        self.assertIn("hierlib$Bonus", generators[-1].hierarchies)

    def test_the_scan_raises_only_need_hierarchy(self):
        self.assertTrue(issubclass(diagnostics.NeedHierarchy, diagnostics.Rejoin))


if __name__ == "__main__":
    unittest.main()
