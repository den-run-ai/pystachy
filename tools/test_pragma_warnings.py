"""A comment spelled as a pragma where it has no effect is a warning, not a silent comment.

A pragma (docs/language.md#pragmas) applies only where its exact text is a line among the comment
and blank lines before a module's first statement. A misspelt one ("# pystachy: dynamc-any",
"#Pystachy:static") or one after the first statement, a docstring included, used to be an ordinary
comment that left the module as it was without saying so. The compiler now warns of it on stderr,
once a compilation, and compiles the program exactly as before: the warning changes no IR, status
or other diagnostic. Text in strings and prose comments such as "# Pystachy: the classes work..."
are not pragmas, and v0.9.0's identity-inert comment is accepted silently.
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

PLAIN = "# an ordinary comment"

MISSPELT = """# pystachy: dynamc-any
print(1)
"""

# a pragma after the module's docstring: the module does not opt in (x is inferred as an int)
LATE = '''"""A module with a docstring."""
# pystachy: dynamic-any
from typing import Any

x: Any = 1
print(x + 1)
'''

CASED = """#Pystachy:Static
print(2)
"""

# comment-like text in strings, prose comments, the retired comment and real pragmas: no warning
QUIET = '''# pystachy: dynamic-any
# pystachy: identity-inert
# Pystachy: the classes work as they do without it, whichever way the module names them.
from typing import Any

s = """
# pystachy: statc
"""
t = "# pystachy: nope"
v: Any = [s, t]
print(len(v))  # Pystachy: prose after code
'''

USES_HELPER = """import helper
print(helper.f())
"""

HELPER = '''# pystachy: python-int
"""A helper with a second pragma after its docstring."""
# pystachy: python-int


def f() -> int:
    return 2 ** 70
'''

# a display of values that no one type holds, rejected unless the module opts in: with
# PYSTACHY_DYNAMIC_ANY_FALLBACK=1 the compilation loads the program again with it opted in
RELOADS = """# pystachy: dynamc-any
doc = {"name": "x", "tags": ["a", "b"], "size": 3}
for k in doc:
    print(k, doc[k])
"""


def plain(source, line):
    # source with its line line (1-based) an ordinary comment: the same lines, so the same IR
    lines = source.split("\n")
    lines[line - 1] = PLAIN
    return "\n".join(lines)


class PragmaWarningTests(unittest.TestCase):
    def compile(self, source, helper=None, fallback=False):
        # (exit status, IR or "", stderr) of compiling source as the main module, with helper.py
        # (source text) beside it, with or without PYSTACHY_DYNAMIC_ANY_FALLBACK=1
        err = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp:
            if helper is not None:
                Path(tmp, "helper.py").write_text(helper)
            with patch.dict(os.environ, {}), patch.object(diagnostics, "SRC", "pragma_probe.py"), contextlib.redirect_stderr(err):
                os.environ.pop("PYSTACHY_DYNAMIC_ANY_FALLBACK", None)
                if fallback:
                    os.environ["PYSTACHY_DYNAMIC_ANY_FALLBACK"] = "1"
                try:
                    ir = driver.compile_program("pragma_probe.py", source, [tmp, str(ROOT / "lib")], "")
                except SystemExit as e:
                    return (e.code, "", err.getvalue())
        return (0, ir, err.getvalue())

    def assertWarnsOnly(self, source, line, text, helper=None, plain_helper=None):
        # source compiles as with its line line an ordinary comment, and warns once, of text
        status, ir, err = self.compile(source, helper)
        self.assertEqual(status, 0, err)
        self.assertEqual(err.count("warning:"), 1, err)
        self.assertIn(text, err)
        self.assertTrue(diagnostics.WARNED[0])
        quiet = self.compile(source if plain_helper is not None else plain(source, line), plain_helper or helper)
        self.assertEqual(quiet, (0, ir, ""))
        self.assertFalse(diagnostics.WARNED[0])

    def test_misspelt_pragma_warns_and_changes_nothing(self):
        self.assertWarnsOnly(MISSPELT, 1, "pragma_probe.py:1: warning: '# pystachy: dynamc-any' is not a Pystachy pragma and has no effect: the pragmas are '# pystachy: dynamic-any', '# pystachy: static', '# pystachy: python-int'")

    def test_pragma_after_the_first_statement_warns_and_does_not_opt_in(self):
        self.assertWarnsOnly(LATE, 2, "pragma_probe.py:2: warning: '# pystachy: dynamic-any' has no effect here: a pragma applies only among the comment and blank lines before the module's first statement (a docstring is one)")

    def test_case_and_spacing_name_the_exact_spelling(self):
        self.assertWarnsOnly(CASED, 1, "pragma_probe.py:1: warning: '#Pystachy:Static' has no effect: the pragma is spelled exactly '# pystachy: static'")

    def test_strings_prose_and_the_retired_comment_are_quiet(self):
        status, _, err = self.compile(QUIET)
        self.assertEqual((status, err), (0, ""))
        self.assertFalse(diagnostics.WARNED[0])

    def test_imported_module_warns_at_its_own_line(self):
        self.assertWarnsOnly(USES_HELPER, 0, "helper.py:3: warning: '# pystachy: python-int' has no effect here", HELPER, plain(HELPER, 3))

    def test_each_place_warns_once_although_the_program_loads_again(self):
        loads = []
        load = driver.load_program

        def observed(*args):
            loads.append(True)
            return load(*args)

        with patch.object(driver, "load_program", observed):
            status, _, err = self.compile(RELOADS, fallback=True)
        self.assertEqual(status, 0, err)
        self.assertGreater(len(loads), 1)
        self.assertEqual(err.count("warning: '# pystachy: dynamc-any'"), 1, err)
        self.assertIn("warning: retrying with pragma_probe.py compiled with dynamic Any", err)

    def test_every_pragma_constant_is_known(self):
        # a new pragma must join PRAGMAS, or its correct spelling would warn
        spelled = [v for k, v in vars(diagnostics).items() if k.endswith("PRAGMA") and isinstance(v, str)]
        self.assertEqual(sorted(spelled), sorted(diagnostics.PRAGMAS))
        for p in diagnostics.PRAGMAS + [diagnostics.RETIRED]:
            self.assertTrue(diagnostics.pragma_like(p), p)
        for c in ["# Pystachy: the classes work as they do", "# pystachy dynamic-any", "#", "# pystachy:"]:
            self.assertFalse(diagnostics.pragma_like(c), c)


if __name__ == "__main__":
    unittest.main()
