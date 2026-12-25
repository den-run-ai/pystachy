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
without that compiles to the same IR (typing.cast(list, v) keeps v's own type). An annotation is
bare as the program writes it (the list of list[int] is none), and only the error that such an
annotation is unsupported starts the compiler again: any other error is reported as it is.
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

from src.pystachy_compiler import diagnostics, driver, dynamic, gen  # noqa: E402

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

# bare containers inside other annotations, in a program that compiles with each unsupported as
# before: a compilation with the meaning would reject it (a list[int] is no list[Any])
BAREINSIDE = """# pystachy: dynamic-any
from typing import Any, Callable, Union
def size(d: Union[dict[str, Any], list]) -> int:
    return len(d)
def apply(f: Callable[[list], Any], xs: list[int]) -> Any:
    return f(xs)
nums = [1, 2, 3]
print(size(nums), size({"a": 1}), apply(len, nums))
"""

# containers that are subscripted as written, in an opted-in module: no annotation of it is bare
SUBSCRIPTED = """# pystachy: dynamic-any
from typing import Dict, List, Optional
def f(xs: list[int], names: Optional[Dict[str, List[int]]] = None) -> tuple[int, ...]:
    return (len(xs),)
print(f([1]))
"""

# a class whose field is an Iterable, in a static module: compiled again from the start with the
# field a stored interface, once a program that uses it fails (tools/test_iter_field_retry.py)
SPANS = """# pystachy: static
from typing import Iterable


class Info:
    span: Iterable[int]

    def __init__(self, line: int, span: Iterable[int] | None = None) -> None:
        self.line = line
        self.span = span or [line]
"""

USES_SPANS = """# pystachy: dynamic-any
import json
from helper import Info
doc = json.loads('{"n": 1}')
print(doc)
i = Info(1, (4, 5))
print(i.line, list(i.span))
"""

# JSON results that nothing types, in displays: each is typed in a dry run before it is compiled
JSONDISPLAYS = """# pystachy: dynamic-any
import json
b = [json.loads("1")]
c = [json.loads("2"), json.loads("[3]")]
print(b, c)
"""

# a template of another module that fails for the JSONValue its caller gives it, where the
# caller's file name holds another module's after " at " (q at y/a/util.py and y/a/util.py)
AT_FILES = {
    "main.py": "from util import run\nfrom a.util import other\n\nprint(other())\nrun()\n",
    "q at y/a/util.py": "import json\nfrom tpl import numbers\n\n\ndef run() -> None:\n    issues = json.loads('[{\"n\": 2}, {\"n\": 1}, {\"n\": 2}]')\n    print(sorted(numbers(issues)))\n",
    "tp/tpl.py": "def numbers(issues):\n    return {issue[\"n\"] for issue in issues}\n",
    "y/a/__init__.py": "",
    "y/a/util.py": "def other() -> int:\n    return 1\n",
}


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

    def counted(self, source, fallback, helper=None):
        # compile()'s result without its timing records, and how many attempts the compilation
        # made: the program.attempt records of PYSTACHY_TIMING=1, one for each
        with patch.dict(os.environ, {"PYSTACHY_TIMING": "1"}):
            status, ir, err = self.compile(source, fallback, helper)
        lines = err.splitlines(keepends=True)
        return (status, ir, "".join(x for x in lines if not x.startswith("pystachy-timing\t"))), len([x for x in lines if x.startswith("pystachy-timing\tprogram.attempt\t")])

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

    def test_failing_program_makes_no_attempt_for_a_container_that_is_not_bare(self):
        # (a subscripted container is no bare annotation, in the program or in the library's
        # modules, and neither is typing.cast()'s type: the error is reported by the one attempt)
        wrong = "print(undefined_name)\n"
        for source in [SUBSCRIPTED, BARECAST, "# pystachy: dynamic-any\nimport json\nprint(json.dumps([1]))\n"]:
            plain, attempts = self.counted(source, False)
            self.assertEqual((plain[0], plain[2], attempts), (0, "", 1), source)
            (status, _, err), attempts = self.counted(source + wrong, False)
            self.assertEqual(status, 1)
            self.assertEqual(err, f"fallback_probe.py:{source.count(chr(10)) + 1}: error: name 'undefined_name' is not defined\n")
            self.assertEqual(attempts, 1, source)
        # (the fallback's levels are one attempt each: the module's opt-in, then its JSON results)
        (status, _, err), attempts = self.counted(JSONDOC + wrong, True)
        self.assertEqual(status, 1)
        self.assertEqual(err.count("warning: retrying with"), 2)
        self.assertEqual(err.count("error:"), 1)
        self.assertTrue(err.endswith(f"fallback_probe.py:{JSONDOC.count(chr(10)) + 1}: error: name 'undefined_name' is not defined\n"), err)
        self.assertEqual(attempts, 3)
        # (and a bare annotation, as written, is one more: the compilation with its meaning)
        (status, _, err), attempts = self.counted(BARE, False)
        self.assertEqual((status, err, attempts), (0, "", 2))

    def test_cast_keeps_its_type_in_the_compilation_with_bare_containers(self):
        # (cast(list, v) types nothing there either: v's own list[int] is what nums declares)
        source = BARECAST + "def count(rows: list) -> int:\n    return len(rows)\nprint(count([1, 'a']))\n"
        (status, ir, err), modes = self.attempts(source, False)
        self.assertEqual((status, err), (0, ""))
        self.assertEqual(modes[-1], 3)
        twin = source.replace("cast(list, ", "cast(list[int], ").replace("rows: list)", "rows: list[Any])")
        (status, same, err), modes = self.attempts(twin, False)
        self.assertEqual((status, err), (0, ""))
        self.assertNotIn(3, modes)
        self.assertEqual(ir, same)

    def test_error_that_is_no_bare_container_s_is_reported_as_it_is(self):
        # (the program compiles with its bare containers unsupported, as before. With an error
        # of its own it is not compiled with their meaning, which would reject a call before
        # that error: the error is the program's own, from the attempt that found it)
        (status, _, err), modes = self.attempts(BAREINSIDE, False)
        self.assertEqual((status, err), (0, ""))
        self.assertNotIn(3, modes)
        source = BAREINSIDE + "print(undefined_name)\n"
        with patch.object(diagnostics, "CAPTURE", True), patch.object(diagnostics, "CAPTURED", []):
            (status, _, err), modes = self.attempts(source, False)
            seen = [(d.message, d.file, d.line) for d in diagnostics.CAPTURED]
        self.assertEqual(status, 1)
        self.assertEqual(modes, [1])
        self.assertEqual(err, "fallback_probe.py:9: error: name 'undefined_name' is not defined\n")
        self.assertEqual(seen, [("name 'undefined_name' is not defined", "fallback_probe.py", 9)])
        self.assertEqual(self.counted(source, False)[1], 1)
        self.assertEqual(diagnostics.BAREANN, [0])
        # (with the fallback too: the levels after a module's opt-in find nothing to fall back to)
        self.assertEqual(self.counted(source, True), ((1, "", err), 1))
        # (the error of an unsupported bare container starts the compilation with the meaning,
        # which reports what it finds: here an error that only the meaning makes)
        source = BARE.replace("kept: tuple = (1, \"a\")", "kept: tuple = (1, \"a\"); pair: tuple[int, int] = kept")
        self.assertNotEqual(source, BARE)
        (status, _, err), modes = self.attempts(source, False)
        self.assertEqual(status, 1)
        self.assertEqual(modes[-1], 3)
        self.assertEqual(err.count("error:"), 1)
        self.assertIn("fallback_probe.py:8: error: expected tuple[int,int], got ", err)
        self.assertNotIn("unsupported type annotation", err)
        self.assertEqual(self.compile(BARE, False)[0], 0)

    def test_backend_error_is_reported_with_no_bare_container_retry(self):
        # (a backend's error is not the program's: it is reported as it is, by the attempt
        # whose IR the backend took, whatever bare containers that attempt read)
        calls = []

        def refusing(g):
            calls.append(diagnostics.BAREANN[0])
            diagnostics.fail("the backend refuses", 0)

        err = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp, patch.object(diagnostics, "SRC", "fallback_probe.py"), contextlib.redirect_stderr(err):
            with self.assertRaises(SystemExit):
                driver.compile_program("fallback_probe.py", BAREINSIDE, [tmp, str(ROOT / "lib")], "", refusing)
        self.assertEqual(calls, [0])
        self.assertEqual(err.getvalue().count("error: the backend refuses"), 1)
        self.assertEqual(diagnostics.BAREANN, [0])

    def test_iterable_field_retry_comes_before_the_levels_after_a_module_s_opt_in(self):
        # (as before those levels existed: a program that an Again compiles is compiled so with
        # the fallback too, with no warning, whatever JSON results its modules hold)
        plain, attempts = self.counted(USES_SPANS, False, SPANS)
        self.assertEqual((plain[0], plain[2]), (0, ""))
        self.assertEqual(self.counted(USES_SPANS, True, SPANS), (plain, attempts))

    def test_levels_after_a_module_s_opt_in_are_asked_only_where_the_error_would_be_reported(self):
        # (a program that compiles by its modules' opt-ins alone takes the attempts it took
        # before the other levels existed: none of them is asked about)
        def unasked(line, context, cause):
            raise AssertionError("fallback_choice() asked for a program that a module's opt-in compiles")

        with patch.object(diagnostics, "fallback_choice", unasked):
            for source, helper in [(MIXED, None), (USES_HELPER, DOCUMENT), (USES_HOLDER, HOLDER), (ROUNDED, None), (TYPED, None)]:
                status, _, err = self.compile(source, True, helper)
                self.assertEqual(status, 0, err)
                self.assertNotIn("json.loads()", err)

    def test_json_results_are_those_that_the_attempt_compiled(self):
        # (diagnostics.JSONTYPED is each attempt's own, and no dry run's: what an attempt that
        # was discarded compiled, or code that was typed and dropped, makes no level of the fallback)
        began = []
        dried = []
        program = gen.Gen.program
        typed = dynamic.json_typed

        def observed(g, mods):
            began.append((g, dict(diagnostics.JSONTYPED)))
            return program(g, mods)

        def recorded(line):
            dried.append(began[-1][0].drying)
            return typed(line)

        with patch.object(gen.Gen, "program", observed), patch.object(dynamic, "json_typed", recorded):
            status, _, err = self.compile(opted(JSONDOC), True)
            self.assertEqual(status, 0, err)
            self.assertGreater(len(began), 1)
            self.assertEqual([seen for _, seen in began], [{}] * len(began))
            self.assertGreater(len(dried), 0)
            del dried[:]
            status, _, err = self.compile(JSONDISPLAYS, True)
        self.assertEqual((status, err), (0, ""))
        self.assertGreater(len(dried), 0)
        self.assertEqual(set(dried), {0})

    def test_note_file_is_the_file_of_the_note_s_own_line(self):
        files = ["main.py", "q at y/a/util.py", "y/a/util.py", "tp/tpl.py", "x.py:3 at tp/tpl.py"]
        with patch.object(diagnostics, "FILES", files), patch.object(diagnostics, "SRC", "main.py"):
            for note, k in [("compiling tpl.numbers(list[JSONValue]) for the call at q at y/a/util.py:7", 1),
                            ("compiling tpl.numbers(list[JSONValue]) for the call at y/a/util.py:7", 2),
                            ("compiling util.run() for the call at main.py:5", 0),
                            ("making a tpl.Box at tp/tpl.py:12 (for the call at q at y/a/util.py:7)", 1),
                            ("making a tpl.Box at q at y/a/util.py:7 (for the call at y/a/util.py:12)", 2),
                            ("specializing f for the call at x.py:3 at tp/tpl.py:4: a note", 4),
                            ("compiling f() for the call at y/a/util.py: no line", -1),
                            ("compiling f() with nothing after at", -1)]:
                self.assertEqual(diagnostics.note_file(note), k, note)

    def test_caller_whose_file_name_holds_another_s_falls_back_itself(self):
        # (the template's module opts in, then the module of the call that made it compile,
        # then that module's JSON results: not the module whose name the caller's ends with)
        err = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
            for name, text in AT_FILES.items():
                Path(name).parent.mkdir(parents=True, exist_ok=True)
                Path(name).write_text(text)
            with patch.dict(os.environ, {"PYSTACHY_DYNAMIC_ANY_FALLBACK": "1"}), patch.object(diagnostics, "SRC", "main.py"), contextlib.redirect_stderr(err):
                try:
                    driver.compile_program("main.py", AT_FILES["main.py"], ["q at y/a", "y", "tp", str(ROOT / "lib")], "")
                    status = 0
                except SystemExit as e:
                    status = e.code
        warned = [x for x in err.getvalue().splitlines() if "warning: retrying with" in x]
        self.assertEqual(status, 0, err.getvalue())
        self.assertEqual(len(warned), 3, err.getvalue())
        self.assertIn("retrying with tp/tpl.py compiled with dynamic Any", warned[0])
        self.assertIn("retrying with q at y/a/util.py compiled with dynamic Any", warned[1])
        self.assertIn("retrying with the json.loads() results of q at y/a/util.py held as Any values", warned[2])


if __name__ == "__main__":
    unittest.main()
