"""PYSTACHY_OPT_IN opts every module of a program in, as if each began with its comments (#1208).

A whole-program sweep measures what a default would change without editing sources. With
dynamic-any, each module of the program compiles as it does when its source begins with
'# pystachy: dynamic-any', except a static module; with python-int, as with
'# pystachy: python-int'; Pystachy's own lib/ takes them only with lib; runtime.py takes neither.
A compilation without the setting is unchanged (docs/dynamic-any.md#opting-in-a-whole-program).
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

from src.pystachy_compiler import diagnostics, driver  # noqa: E402
from src.pystachy_compiler.loader import Loader  # noqa: E402

DYNAMIC = "# pystachy: dynamic-any"
INT = "# pystachy: python-int"

# a display of values that no one type holds: rejected unless its module opts in
DOCUMENT = """# A display of values that no one type holds.
def document():
    return {"name": "x", "tags": ["a", "b"], "size": 3, "meta": {"ok": True, "n": None}}
"""

USES_HELPER = """# A program that uses its helper's display.
from opt_in_helper import document

d = document()
for k in d:
    print(k, d[k])
"""

TYPED = """# A program that compiles without either opt-in.
def total(xs: list[int]) -> int:
    t = 0
    for x in xs:
        t += x
    return t


print(total([1, 2, 3]), 2 ** 70 // 3)
"""

STATIC = """# pystachy: static
def scale(n: int) -> int:
    return n * 2
"""

USES_STATIC = """# A program that uses a static helper.
from opt_in_helper import scale

print(scale(21))
"""

USES_LIB = """# A program that uses a module of Pystachy's lib/.
import colorsys

print(colorsys.rgb_to_hsv(0.2, 0.4, 0.6))
"""


def opted(source, pragma):
    # source with its first line, a comment, made the opt-in (the same lines, so the same IR)
    first, rest = source.split("\n", 1)
    assert first.startswith("#") and not first.startswith("# pystachy:")
    return pragma + "\n" + rest


class OptInTests(unittest.TestCase):
    def compile(self, source, setting=None, helper=None):
        # (exit status, IR or "", stderr, {file: (dynamic Any, promoting ints)}) of compiling
        # source as the main module, with opt_in_helper.py (source text) beside it
        err = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp:
            if helper is not None:
                Path(tmp, "opt_in_helper.py").write_text(helper)
            env = {} if setting is None else {"PYSTACHY_OPT_IN": setting}
            with patch.dict(os.environ, env), patch.object(diagnostics, "SRC", "opt_in_probe.py"), contextlib.redirect_stderr(err):
                if setting is None:
                    os.environ.pop("PYSTACHY_OPT_IN", None)
                try:
                    ir = driver.compile_program("opt_in_probe.py", source, [tmp, str(ROOT / "lib")], "")
                    status = 0
                except SystemExit as e:
                    ir, status = "", e.code
                files = {Path(f).name if not f.startswith(str(ROOT / "lib")) else "lib/" + Path(f).name:
                         (k in diagnostics.DYNFILES, k in diagnostics.INTFILES) for k, f in enumerate(diagnostics.FILES)}
        return (status, ir, err.getvalue(), files)

    def test_unset_and_empty_change_nothing(self):
        plain = self.compile(USES_HELPER, None, opted(DOCUMENT, DYNAMIC))
        self.assertEqual(plain[0], 0, plain[2])
        self.assertEqual(self.compile(USES_HELPER, "", opted(DOCUMENT, DYNAMIC)), plain)
        self.assertEqual(self.compile(USES_HELPER, None, DOCUMENT)[0], 1)

    def test_dynamic_any_opts_in_every_user_module(self):
        status, ir, err, files = self.compile(USES_HELPER, "dynamic-any", DOCUMENT)
        self.assertEqual((status, err), (0, ""))
        self.assertEqual(files["opt_in_probe.py"], (True, False))
        self.assertEqual(files["opt_in_helper.py"], (True, False))
        self.assertEqual(ir, self.compile(opted(USES_HELPER, DYNAMIC), None, opted(DOCUMENT, DYNAMIC))[1])

    def test_python_int_opts_in_every_user_module(self):
        status, ir, err, files = self.compile(TYPED, "python-int")
        self.assertEqual((status, err), (0, ""))
        self.assertEqual(files["opt_in_probe.py"], (False, True))
        self.assertEqual(ir, self.compile(opted(TYPED, INT))[1])
        self.assertNotEqual(ir, self.compile(TYPED)[1])

    def test_both_opt_ins(self):
        # (two comment lines first: the opted-in sources keep their lines)
        main, helper = "#\n" + USES_HELPER, "#\n" + DOCUMENT
        status, ir, err, files = self.compile(main, "python-int,dynamic-any", helper)
        self.assertEqual((status, err), (0, ""))
        self.assertEqual(files["opt_in_probe.py"], (True, True))
        self.assertEqual(files["opt_in_helper.py"], (True, True))
        both = DYNAMIC + "\n" + INT + "\n"
        self.assertEqual(ir, self.compile(both + main.split("\n", 2)[2], None, both + helper.split("\n", 2)[2])[1])

    def test_static_module_keeps_its_policy(self):
        status, ir, err, files = self.compile(USES_STATIC, "dynamic-any", STATIC)
        self.assertEqual((status, err), (0, ""))
        self.assertEqual(files["opt_in_helper.py"], (False, False))
        self.assertEqual(files["opt_in_probe.py"], (True, False))
        self.assertEqual(ir, self.compile(opted(USES_STATIC, DYNAMIC), None, STATIC)[1])

    def test_lib_takes_the_opt_ins_only_when_named(self):
        _, _, _, files = self.compile(USES_LIB, "dynamic-any,python-int")
        self.assertEqual(files["lib/colorsys.py"], (False, False))
        self.assertEqual(files["opt_in_probe.py"], (True, True))
        _, _, _, files = self.compile(USES_LIB, "dynamic-any,python-int,lib")
        self.assertEqual(files["lib/colorsys.py"], (True, True))

    def test_runtime_takes_neither(self):
        with patch.dict(diagnostics.OPTIN, {"dynamic-any": True, "python-int": True, "lib": True}):
            ld = Loader([])
            ld.rtmode = True
            diagnostics.DYNFILES.clear()
            diagnostics.INTFILES.clear()
            ld.pragmas("# runtime\n", 0, 1, "runtime.py")
            self.assertEqual((diagnostics.DYNFILES, diagnostics.INTFILES), ({}, {}))
            ld.rtmode = False
            ld.pragmas("# program\n", 0, 1, "program.py")
            self.assertEqual((diagnostics.DYNFILES, diagnostics.INTFILES), ({0: True}, {0: True}))
        diagnostics.DYNFILES.clear()
        diagnostics.INTFILES.clear()

    def test_invalid_values_are_errors(self):
        for value, message in [("bogus", "'bogus' is not dynamic-any, python-int or lib (comma-separated)"),
                               ("dynamic-any,", "'' is not dynamic-any, python-int or lib (comma-separated)"),
                               ("Dynamic-Any", "'Dynamic-Any' is not dynamic-any, python-int or lib (comma-separated)"),
                               ("dynamic-any,dynamic-any", "dynamic-any is named twice"),
                               ("lib", "lib names where the opt-ins apply, and needs dynamic-any or python-int")]:
            with self.subTest(value=value):
                status, ir, err, _ = self.compile(TYPED, value)
                self.assertEqual((status, ir, err), (1, "", f"opt_in_probe.py:0: error: PYSTACHY_OPT_IN: {message}\n"))
                self.assertEqual(diagnostics.OPTIN, {})

    def test_setting_does_not_outlive_its_compilation(self):
        self.assertEqual(self.compile(USES_HELPER, "dynamic-any", DOCUMENT)[0], 0)
        self.assertEqual(self.compile(USES_HELPER, None, DOCUMENT)[0], 1)
        self.assertEqual(diagnostics.OPTIN, {})


if __name__ == "__main__":
    unittest.main()
