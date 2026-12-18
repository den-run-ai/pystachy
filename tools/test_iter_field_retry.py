"""A class body's Iterable field is a stored interface on a second compilation only (#1404).

A field annotated Iterable[X] in a class body is an unsupported annotation, and an
error only where the program uses an imported module's class. A program that declares one and does
not compile is compiled from the start once more, with the field as the stored interface of X,
and that compilation reports what it finds. A program that compiles without it is compiled once,
as before, to the same IR (docs/language/typing.md#class-templates).
"""
import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.pystachy_compiler import diagnostics, driver, gen  # noqa: E402

# a module whose class declares an Iterable field: unsupported where it is declared
HELPER = """from typing import Iterable


class Info:
    span: Iterable[int]

    def __init__(self, line: int, span: Iterable[int] | None = None) -> None:
        self.line = line
        self.span = span or [line]


def after(n: int) -> int:
    return n + 1
"""

UNUSED = """# A program that does not use the class.
from helper import after

print(after(1))
"""

USED = """# A program that uses the class.
from helper import Info, after

i = Info(after(1), (4, 5))
print(i.line, list(i.span), list(Info(3).span))
"""

USED_WRONG = """# A program that uses the class, with an error of its own.
from helper import Info, after

i = Info(after(1), (4, 5))
print(list(i.span) + "x")
"""

UNUSED_WRONG = """# A program that does not use the class, with an error of its own.
from helper import after

print(after(1) + "x")
"""

MISSING = """# A program whose load fails.
from helper import after
import no_such_module_here

print(after(1))
"""

# a display of values that no one type holds: its module falls back to dynamic Any
USED_MIXED = """# A program that uses the class, and falls back to dynamic Any.
from helper import Info

doc = {"name": "x", "tags": ["a", "b"], "size": 3}
i = Info(1, (4, 5))
print(doc["size"], list(i.span))
"""


class IterFieldRetryTests(unittest.TestCase):
    def compile(self, source, retry=True, fallback=False):
        # (exit status, IR or "", stderr, each attempt's ITERFIELDS) of compiling source as the main
        # module, with helper.py beside it; retry False: as a compiler without the second
        # compilation, which sees no such field
        err = io.StringIO()
        modes = []
        program = gen.Gen.program

        def observed(g, mods):
            modes.append(diagnostics.ITERFIELDS[0])
            return program(g, mods)

        env = {"PYSTACHY_DYNAMIC_ANY_FALLBACK": "1"} if fallback else {}
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "helper.py").write_text(HELPER)
            with contextlib.ExitStack() as stack:
                stack.enter_context(patch.dict(os.environ, env))
                stack.enter_context(patch.object(diagnostics, "SRC", "retry_probe.py"))
                stack.enter_context(patch.object(gen.Gen, "program", observed))
                stack.enter_context(contextlib.redirect_stderr(err))
                if not retry:
                    stack.enter_context(patch.object(driver, "iter_fields", lambda body, iters: False))
                if not fallback:
                    os.environ.pop("PYSTACHY_DYNAMIC_ANY_FALLBACK", None)
                try:
                    ir = driver.compile_program("retry_probe.py", source, [tmp, str(ROOT / "lib")], "")
                except SystemExit as e:
                    return (e.code, "", err.getvalue(), modes)
        return (0, ir, err.getvalue(), modes)

    def test_compiling_program_is_compiled_once_as_before(self):
        status, ir, err, modes = self.compile(UNUSED)
        self.assertEqual((status, err), (0, ""))
        self.assertEqual(set(modes), {1})  # (it may be compiled again, and is not)
        before = self.compile(UNUSED, retry=False)
        self.assertEqual(set(before[3]), {0})
        self.assertEqual((status, ir, err), before[:3])

    def test_rejected_program_is_compiled_again(self):
        status, _, err, modes = self.compile(USED, retry=False)
        self.assertEqual(status, 1)
        self.assertIn("retry_probe.py:4: error: class helper.Info is not supported: unsupported type annotation", err)
        status, ir, err, modes = self.compile(USED)
        self.assertEqual((status, err), (0, ""))
        self.assertNotEqual(ir, "")
        self.assertEqual(sorted(set(modes)), [1, 2])
        self.assertEqual(modes, sorted(modes))  # (the second compilation is the last)

    def test_second_compilation_reports_its_own_error(self):
        status, _, err, modes = self.compile(USED_WRONG)
        self.assertEqual(status, 1)
        self.assertEqual(err.count("error:"), 1)
        self.assertIn("retry_probe.py:5: error:", err)
        self.assertNotIn("unsupported type annotation", err)
        self.assertEqual(modes[-1], 2)

    def test_unrelated_error_is_reported_once(self):
        status, _, err, modes = self.compile(UNUSED_WRONG)
        self.assertEqual(status, 1)
        self.assertEqual(err.count("error:"), 1)
        self.assertEqual(modes[-1], 2)
        self.assertEqual((status, "", err), self.compile(UNUSED_WRONG, retry=False)[:3])

    def test_load_error_is_not_compiled_again(self):
        status, _, err, modes = self.compile(MISSING)
        self.assertEqual(status, 1)
        self.assertEqual(err.count("error:"), 1)
        self.assertEqual(modes, [])
        self.assertEqual((status, "", err), self.compile(MISSING, retry=False)[:3])

    def test_fallback_starts_again_without_its_modules(self):
        # (the first compilation opts modules in until none helps; the second starts typed)
        status, ir, err, modes = self.compile(USED_MIXED, fallback=True)
        self.assertEqual(status, 0, err)
        self.assertIn("warning: retrying from the start", err)
        self.assertNotIn("error:", err)
        self.assertEqual(modes[-1], 2)
        tail = err[err.index("warning: retrying from the start") :]
        self.assertEqual(tail.count("compiled with dynamic Any, as if"), 1)  # (the main module alone)
        self.assertIn("retry_probe.py compiled with dynamic Any", tail)

    def test_one_compilation_from_the_final_facts_gives_the_same_ir(self):
        # (what tools/inference_restarts.py --oracle compares: the second compilation is a fact)
        status, ir, err, modes = self.compile(USED)
        fresh = driver.Facts

        def second():
            facts = fresh()
            facts.iterfields = True
            return facts

        with patch.object(driver, "Facts", second):
            seeded = self.compile(USED)
        self.assertEqual(seeded[:3], (status, ir, err))
        self.assertEqual(set(seeded[3]), {2})
        self.assertEqual(len(seeded[3]), len([m for m in modes if m == 2]))

    def test_mode_does_not_outlive_its_compilation(self):
        self.assertEqual(self.compile(USED)[0], 0)
        self.assertEqual(diagnostics.ITERFIELDS[0], 0)
        self.assertEqual(self.compile(USED_WRONG)[0], 1)
        self.assertEqual(diagnostics.ITERFIELDS[0], 0)
        self.assertEqual(diagnostics.FORCEDYN, {})


if __name__ == "__main__":
    unittest.main()
