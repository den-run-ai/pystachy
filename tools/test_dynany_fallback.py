"""PYSTACHY_DYNAMIC_ANY_FALLBACK=1 retries a rejected module with dynamic Any (#1529).

Without the setting, a module whose code the compiler rejects is an error. With it, the error in
the code of a module that neither opts in nor is static makes the compiler start again with that
module opted in, once per module, and warn with the error it fell back from. A program that
compiles without the setting compiles to the same IR with it. A module that falls back compiles to
the IR it has when its source opts in (docs/dynamic-any.md#falling-back-to-dynamic-any).

An error that no module's opt-in takes has two more levels. Where a module compiled with dynamic
Any holds json.loads() results that nothing types, the compiler starts again with those results
Any values, as if each were annotated Any; and where the failing code is a template's, the modules
whose calls made it compile take either level after its own module.

Apart from the setting, a bare list, dict, set, frozenset or tuple as an annotation of a module
that compiles Any as dynamic values is the container of Any items, in a program that would not
compile otherwise: the compiler starts again once, with no warning. A program that compiles
without that compiles to the same IR (typing.cast(list, v) keeps v's own type).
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

# rejected with dynamic Any while its json.loads() result is a JSONValue (a set's item must be
# hashable), compiled once that result is an Any value
JSONDOC = """# A JSON document's values in a set.
import json
from typing import Any
issues = json.loads('[{"n": 1, "tags": ["a"]}, {"n": 2, "tags": []}]')
seen = set()
for issue in issues:
    seen.add(issue["n"])
print(sorted(seen))
"""

# a JSON document read with the typed decoder's narrowing: compiles with and without dynamic Any
JSONTYPED = """# A JSON document narrowed as it is read.
import json

doc = json.loads('{"n": 1}')
if isinstance(doc, dict):
    n = doc["n"]
    if isinstance(n, int):
        print(n + 1)
"""

# an opted-in module whose Counter() binds no type variable, after a JSON document it narrows:
# the type variable is Any there, with no retry (an error that the compiler takes otherwise is
# no reason to fall back)
JSONCOUNTER = """# pystachy: dynamic-any
import json
from collections import Counter

doc = json.loads('{"n": 1}')
counts = Counter()
counts["a"] += 1
if isinstance(doc, dict):
    n = doc["n"]
    if isinstance(n, int):
        print(n + 1, counts["a"])
"""

# a template in a module of its own, which fails for the JSONValue its caller gives it
TEMPLATE = """# A template that makes a set of what it is given.
def numbers(issues):
    return {issue["n"] for issue in issues}
"""

USES_TEMPLATE = """# A program whose JSON document a template of another module reads.
import json
from helper import numbers
from typing import Any
issues = json.loads('[{"n": 2}, {"n": 1}, {"n": 2}]')
print(sorted(numbers(issues)))
"""

# bare containers as annotations in an opted-in module: unsupported unless the program is compiled
# again with each as the container of Any items
BARE = """# pystachy: dynamic-any
from typing import Any, Dict, cast
def tally(rows: list, seen: Dict) -> dict:
    out: dict = {}
    for row in rows:
        out[row] = seen.get(row, 0) + 1
    return out
kept: tuple = (1, "a")
print(tally([1, "a", 1], {1: 2}), kept)
"""

# a bare container that a compiling program names where nothing is declared: cast() takes an
# unsupported type for none, so the display keeps its own type (list[int]), which the annotation
# of nums needs. With the bare container's meaning, list[Any], it would not compile
BARECAST = """# pystachy: dynamic-any
from typing import Any, cast
nums: list[int] = cast(list, [1, 2])
nums.append(3)
print(nums)
"""

# a bare container read after a JSON document narrowed as it is read, in an opted-in module: the
# error that the container makes is no reason to hold the document's values as Any values
BAREJSON = """# pystachy: dynamic-any
import json
doc = json.loads('{"n": [1, 2]}')
def size(rows):
    out: list = rows
    return len(out)
if isinstance(doc, dict):
    print(size([1, "a"]), doc["n"])
"""


def opted(source):
    # source with its first line, a comment, made the opt-in (the same lines, so the same IR)
    first, rest = source.split("\n", 1)
    assert first.startswith("#") and first != PRAGMA
    return PRAGMA + "\n" + rest


def annotated(source):
    # source with its json.loads() result annotated Any (the same lines, so the same IR)
    assert source.count("from typing import Any") == 1 and source.count("issues = json.loads(") == 1
    return source.replace("issues = json.loads(", "issues: Any = json.loads(")


def spelled(source):
    # source with its bare containers written as the containers of Any items (the same lines)
    for bare, full in [("rows: list,", "rows: list[Any],"), ("seen: Dict)", "seen: Dict[Any, Any])"), ("-> dict:", "-> dict[Any, Any]:"),
                       ("out: dict =", "out: dict[Any, Any] ="), ("kept: tuple =", "kept: tuple[Any, ...] =")]:
        assert source.count(bare) == 1, bare
        source = source.replace(bare, full)
    return source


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
        self.assertEqual(self.compile(JSONDOC, True)[0], 0)
        self.assertEqual(self.compile(JSONDOC, False)[0], 1)
        self.assertEqual(diagnostics.FORCEDYN, {})
        self.assertEqual(diagnostics.FORCEJSON, {})
        self.assertEqual(diagnostics.JSONTYPED, {})

    def test_json_results_fall_back_to_any_in_an_opted_in_module(self):
        status, _, err = self.compile(opted(JSONDOC), False)
        self.assertEqual(status, 1)
        self.assertIn("fallback_probe.py:7: error:", err)
        status, ir, err = self.compile(opted(JSONDOC), True)
        self.assertEqual(status, 0, err)
        self.assertEqual(err.count("warning:"), 1)
        self.assertIn("warning: retrying with the json.loads() results of fallback_probe.py held as Any values, as if each were annotated Any (fallback_probe.py:7: ", err)
        self.assertNotIn("error:", err)
        self.assertEqual(ir, self.compile(annotated(opted(JSONDOC)), False)[1])

    def test_rejected_json_program_takes_both_levels_in_order(self):
        status, _, err = self.compile(JSONDOC, False)
        self.assertEqual(status, 1)
        status, ir, err = self.compile(JSONDOC, True)
        self.assertEqual(status, 0, err)
        self.assertEqual(err.count("warning:"), 2)
        self.assertLess(err.index("fallback_probe.py compiled with dynamic Any"), err.index("the json.loads() results of fallback_probe.py held as Any values"))
        self.assertEqual(ir, self.compile(annotated(opted(JSONDOC)), False)[1])

    def test_compiling_json_program_keeps_its_typed_results(self):
        # (what compiles keeps the typed decoder and its JSONValue results: no level is tried)
        for source in [JSONTYPED, opted(JSONTYPED), JSONCOUNTER]:
            plain = self.compile(source, False)
            self.assertEqual(plain[0], 0, plain[2])
            self.assertEqual(self.compile(source, True), plain)

    def test_json_level_is_tried_once_and_reports_the_error_it_finds(self):
        # (a class made at run time is rejected whatever its module's JSON results are)
        source = JSONDOC + UNHELPED.split("\n", 1)[1]
        status, _, err = self.compile(source, True)
        self.assertEqual(status, 1)
        self.assertEqual(err.count("warning:"), 2)
        self.assertEqual(err.count("the json.loads() results of"), 1)
        self.assertEqual(err.count("error:"), 1)
        self.assertIn("fallback_probe.py:9: error:", err)

    def test_template_error_falls_back_in_its_callers_after_its_module(self):
        status, _, err = self.compile(USES_TEMPLATE, False, TEMPLATE)
        self.assertEqual(status, 1)
        self.assertIn("helper.py:3: error:", err)
        self.assertIn("for the call at fallback_probe.py:6", err)
        status, ir, err = self.compile(USES_TEMPLATE, True, TEMPLATE)
        self.assertEqual(status, 0, err)
        self.assertEqual(err.count("warning:"), 3)
        first = err.index("helper.py compiled with dynamic Any")
        second = err.index("retrying with fallback_probe.py compiled with dynamic Any")
        third = err.index("the json.loads() results of fallback_probe.py held as Any values")
        self.assertLess(first, second)
        self.assertLess(second, third)
        self.assertEqual(ir, self.compile(annotated(opted(USES_TEMPLATE)), False, opted(TEMPLATE))[1])

    def test_static_caller_keeps_a_template_error(self):
        source = "# pystachy: static\n" + USES_TEMPLATE.split("\n", 1)[1]
        status, _, err = self.compile(source, True, TEMPLATE)
        self.assertEqual(status, 1)
        self.assertEqual(err.count("warning:"), 1)
        self.assertIn("helper.py compiled with dynamic Any", err)
        self.assertIn("helper.py:3: error:", err)

    def attempts(self, source, fallback):
        # compile()'s result, and diagnostics.BAREANN as each attempt's code began to compile
        modes = []
        program = gen.Gen.program

        def observed(g, mods):
            modes.append(diagnostics.BAREANN[0])
            return program(g, mods)

        with patch.object(gen.Gen, "program", observed):
            result = self.compile(source, fallback)
        return result, modes

    def test_bare_container_holds_any_items_where_the_program_would_not_compile(self):
        (status, ir, err), modes = self.attempts(BARE, False)
        self.assertEqual(status, 0, err)
        self.assertEqual(err, "")  # (no warning: it is what the annotation says)
        self.assertEqual(modes[0], 1)
        self.assertEqual(modes[-1], 3)
        self.assertNotIn(1, modes[modes.index(3):])  # (one compilation from the start with it)
        (status, twin, err), modes = self.attempts(spelled(BARE), False)
        self.assertEqual(status, 0, err)
        self.assertNotIn(3, modes)  # (the containers as written need no second compilation)
        self.assertEqual(ir, twin)

    def test_bare_container_of_a_compiling_program_keeps_what_it_meant(self):
        # (a program that compiles is compiled once, with the bare container unsupported as before)
        (status, ir, err), modes = self.attempts(BARECAST, False)
        self.assertEqual(status, 0, err)
        self.assertEqual(err, "")
        self.assertNotIn(3, modes)
        twin = BARECAST.replace("cast(list, ", "cast(list[int], ")
        self.assertNotEqual(twin, BARECAST)
        self.assertEqual(ir, self.compile(twin, False)[1])
        self.assertEqual(self.compile(BARECAST, True), (status, ir, err))
        # (as the container of Any items it would be an error: the meaning is not applied there)
        status, _, err = self.compile(BARECAST.replace("cast(list, ", "cast(list[Any], "), False)
        self.assertEqual(status, 1)

    def test_bare_container_retry_reports_the_error_it_finds(self):
        # (a class made at run time is rejected whatever the bare container means: one error)
        source = BARE + UNHELPED.split("\n", 1)[1]
        (status, _, err), modes = self.attempts(source, False)
        self.assertEqual(status, 1)
        self.assertEqual(err.count("error:"), 1)
        self.assertEqual(err.count("warning:"), 0)
        self.assertIn("fallback_probe.py:10: error:", err)
        self.assertEqual(diagnostics.BAREANN, [0])

    def test_bare_container_stays_unsupported_in_a_typed_module(self):
        source = "# A typed module.\n" + BARE.split("\n", 1)[1]
        (status, _, err), modes = self.attempts(source, False)
        self.assertEqual(status, 1)
        self.assertIn("unsupported type annotation", err)
        self.assertNotIn(3, modes)
        self.assertEqual(diagnostics.BAREANN, [0])
        # (with the setting its module opts in first, with a warning, and then its containers
        # are those of Any items: the IR of the opted-in program)
        status, ir, err = self.compile(source, True)
        self.assertEqual(status, 0, err)
        self.assertEqual(err.count("warning:"), 1)
        self.assertIn("compiled with dynamic Any", err)
        self.assertEqual(ir, self.compile(BARE, False)[1])
        self.assertEqual(diagnostics.BAREANN, [0])

    def test_bare_container_is_tried_before_a_module_s_json_results_become_any(self):
        # (the JSON document keeps its typed results: only the bare container needed a meaning)
        plain = self.compile(BAREJSON, False)
        self.assertEqual(plain[0], 0, plain[2])
        self.assertEqual(plain[2], "")
        self.assertEqual(self.compile(BAREJSON, True), plain)
        self.assertEqual(diagnostics.FORCEJSON, {})


if __name__ == "__main__":
    unittest.main()
