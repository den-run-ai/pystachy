"""PYSTACHY_DYNAMIC_ANY_FALLBACK=1 retries a rejected module with dynamic Any (#1529).

Without the setting, a module whose code the compiler rejects is an error. With it, the error in
the code of a module that neither opts in nor is static makes the compiler start again with that
module opted in, once per module, and warn with the error it fell back from. A program that
compiles without the setting compiles to the same IR with it. A module that falls back compiles to
the IR it has when its source opts in (docs/dynamic-any.md#falling-back-to-dynamic-any).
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

PRAGMA = "# pystachy: dynamic-any"

# a JSON-like display, whose values no one type holds: rejected unless its module opts in
DOCUMENT = """# A display of values that no one type holds.
def document():
    return {"name": "x", "tags": ["a", "b"], "size": 3, "meta": {"ok": True, "n": None}}
"""

MIXED = """# A display of values that no one type holds.
doc = {"name": "x", "tags": ["a", "b"], "size": 3}
for k in doc:
    print(k, doc[k])
"""

USES_HELPER = """# A program whose imported module falls back.
from helper import document

d = document()
for k in d:
    print(k, d[k])
"""

# a class whose field is Any: unsupported where it is declared, an error where code uses it
HOLDER = """# A class that holds Any values.
from typing import Any


class Holder:
    def __init__(self, value: Any) -> None:
        self.value: Any = value
"""

# a main module that opts in, using the class of a module that does not
USES_HOLDER = """# pystachy: dynamic-any
from helper import Holder

h = Holder([1, "two"])
print(h.value)
"""

TYPED = """# A program that compiles without dynamic Any.
def total(xs: list[int]) -> int:
    t = 0
    for x in xs:
        t += x
    return t


print(total([1, 2, 3]))
"""

STATIC = """# pystachy: static
doc = {"name": "x", "tags": ["a", "b"]}
print(doc)
"""

# a restart whose next attempt is a round from mark A (a join prepare reads: driver.compile_program),
# before the code that falls back
ROUNDED = """# A field joined after prepare read it, then a display of values that no one type holds.
class Box:
    def __init__(self) -> None:
        self.v = 0


b = Box()
b.v = "x"
print(b.v)
doc = {"name": "x", "tags": ["a", "b"], "size": 3}
for k in doc:
    print(k, doc[k])
"""

# rejected with dynamic Any too: the fallback retries once and reports the error it finds
UNHELPED = """# A class made at run time.
C = type("C", (), {})
print(C)
"""


def opted(source):
    # source with its first line, a comment, made the opt-in (the same lines, so the same IR)
    first, rest = source.split("\n", 1)
    assert first.startswith("#") and first != PRAGMA
    return PRAGMA + "\n" + rest


class FallbackTests(unittest.TestCase):
    def compile(self, source, fallback, helper=None):
        # (exit status, IR or "", stderr) of compiling source as the main module, with helper.py
        # (source text) beside it, with or without the setting
        err = io.StringIO()
        env = {"PYSTACHY_DYNAMIC_ANY_FALLBACK": "1"} if fallback else {}
        with tempfile.TemporaryDirectory() as tmp:
            if helper is not None:
                Path(tmp, "helper.py").write_text(helper)
            with patch.dict(os.environ, env), patch.object(diagnostics, "SRC", "fallback_probe.py"), contextlib.redirect_stderr(err):
                if not fallback:
                    os.environ.pop("PYSTACHY_DYNAMIC_ANY_FALLBACK", None)
                try:
                    ir = driver.compile_program("fallback_probe.py", source, [tmp, str(ROOT / "lib")], "")
                except SystemExit as e:
                    return (e.code, "", err.getvalue())
        return (0, ir, err.getvalue())

    def test_compiling_program_is_unchanged(self):
        for source in [TYPED, opted(MIXED)]:
            plain = self.compile(source, False)
            fell = self.compile(source, True)
            self.assertEqual(plain[0], 0)
            self.assertEqual(fell, plain)

    def test_rejected_main_module_compiles_as_if_opted_in(self):
        status, _, err = self.compile(MIXED, False)
        self.assertEqual(status, 1)
        self.assertIn("fallback_probe.py:2: error:", err)
        status, ir, err = self.compile(MIXED, True)
        self.assertEqual(status, 0)
        self.assertEqual(err.count("warning:"), 1)
        self.assertIn("warning: retrying with fallback_probe.py compiled with dynamic Any", err)
        self.assertIn("(fallback_probe.py:2: ", err)
        self.assertNotIn("error:", err)
        self.assertEqual(ir, self.compile(opted(MIXED), False)[1])

    def test_rejected_imported_module_falls_back_alone(self):
        status, _, err = self.compile(USES_HELPER, False, DOCUMENT)
        self.assertEqual(status, 1)
        self.assertIn("helper.py:3: error:", err)
        status, ir, err = self.compile(USES_HELPER, True, DOCUMENT)
        self.assertEqual(status, 0)
        self.assertEqual(err.count("warning:"), 1)
        self.assertIn("helper.py compiled with dynamic Any", err)
        self.assertNotIn("fallback_probe.py compiled", err)
        self.assertEqual(ir, self.compile(USES_HELPER, False, opted(DOCUMENT))[1])

    def test_declaration_error_falls_back_in_the_declaring_module(self):
        # (reported where the opted-in main module uses the class: its own module falls back)
        status, _, err = self.compile(USES_HOLDER, False, HOLDER)
        self.assertEqual(status, 1)
        self.assertIn("fallback_probe.py:4: error: class helper.Holder is not supported", err)
        status, ir, err = self.compile(USES_HOLDER, True, HOLDER)
        self.assertEqual(status, 0)
        self.assertEqual(err.count("warning:"), 1)
        self.assertIn("helper.py compiled with dynamic Any", err)
        self.assertIn("(fallback_probe.py:4: class helper.Holder is not supported", err)
        self.assertEqual(ir, self.compile(USES_HOLDER, False, opted(HOLDER))[1])

    def test_fallback_after_a_round_compiles_from_the_start(self):
        # (the attempt after a Fallback is not a round from the mark of the one before it, which
        # had not opted the module in: it loads and normalizes the program again)
        rounds = []
        program = gen.Gen.program

        def observed(g, mods):
            rounds.append((g.normal is not None, dict(diagnostics.FORCEDYN)))
            return program(g, mods)

        with patch.object(gen.Gen, "program", observed):
            status, ir, err = self.compile(ROUNDED, True)
        self.assertEqual(status, 0, err)
        fell = [k for k in range(1, len(rounds)) if rounds[k][1] != rounds[k - 1][1]]
        self.assertEqual(len(fell), 1, rounds)
        self.assertTrue(rounds[fell[0] - 1][0], rounds)  # (the Fallback came in a round)
        self.assertFalse(rounds[fell[0]][0], rounds)
        self.assertEqual(ir, self.compile(opted(ROUNDED), False)[1])

    def test_static_module_keeps_its_error(self):
        plain = self.compile(STATIC, False)
        self.assertEqual(plain[0], 1)
        self.assertEqual(self.compile(STATIC, True), plain)

    def test_unhelped_module_reports_its_error_after_one_retry(self):
        status, _, plain = self.compile(UNHELPED, False)
        self.assertEqual(status, 1)
        status, _, err = self.compile(UNHELPED, True)
        self.assertEqual(status, 1)
        self.assertEqual(err.count("warning:"), 1)
        self.assertIn("warning: retrying with fallback_probe.py compiled with dynamic Any", err)  # (not compiled: it failed)
        self.assertEqual(err.count("error:"), 1)
        self.assertTrue(err.endswith(plain))

    def test_fallback_does_not_outlive_its_compilation(self):
        self.assertEqual(self.compile(MIXED, True)[0], 0)
        self.assertEqual(self.compile(MIXED, False)[0], 1)
        self.assertEqual(diagnostics.FORCEDYN, {})
        self.assertFalse(diagnostics.FALLBACK)


if __name__ == "__main__":
    unittest.main()
