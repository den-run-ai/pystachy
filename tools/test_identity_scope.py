"""Numeric identity tracking covers every module of a program that uses dynamic Any (#1942).

A program that does not opt in but imports a module that does (tomllib) tracks numeric identity in
all of its code, in one pass: one number is one object wherever it goes, as in CPython. A program
without dynamic Any tracks none. The `# pystachy: identity-inert` marker is accepted and changes
nothing (docs/dynamic-any.md#identity-scope).
"""
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.pystachy_compiler import driver, lowering  # noqa: E402

# a number's box made, or a list item's companion read or written
BOXING = re.compile(r"@pys_dyn_(int|float)(_box)?\(|@pys_list_\w*identity\(")

COUNTER = """
class Counter:
    def __init__(self) -> None:
        self.pos = 0
        self.n = 0

    def step(self, k: int) -> None:
        for i in range(k):
            self.pos = self.pos + i
            self.n += 1


def total(xs: list[int]) -> int:
    t = 0
    for x in xs:
        y = x
        t += y
    return t


c = Counter()
c.step(1000)
print(c.pos, c.n, total([1000, 2000]))
"""

SCOPELIB = """# pystachy: dynamic-any
from typing import Any, Callable, Iterator

kept: list[Any] = []
LIMIT = 1000


class Pair:
    def __init__(self, a: int) -> None:
        self.a = a


def keep(x: Any) -> None:
    kept.append(x)


def half(n: int) -> int:
    return n // 2


def table(text: str) -> dict[str, Any]:
    n = int(text)
    return {"a": n, "b": n, "s": text}


def same(a: Any, b: Any) -> bool:
    return a is b


def call(f: Callable[[str], Any], text: str) -> Any:
    return f(text)


def make() -> Pair:
    return Pair(LIMIT)


def total(xs: list[int]) -> int:
    return sum(xs)


def first(it: Iterator[int]) -> int:
    return next(it)
"""


def functions(ir):
    # each function the IR defines, by its symbol, with its body's text
    found = {}
    name = ""
    body = []
    for line in ir.splitlines():
        if line.startswith("define "):
            name = re.sub(r"\(.*", "", line).split(" ")[-1]
            body = []
        elif line == "}" and name != "":
            found[name] = "\n".join(body)
            name = ""
        elif name != "":
            body.append(line)
    return found


class IdentityScopeTests(unittest.TestCase):
    def compile(self, source, helper=True, extra=None):
        # the IR and every pass's Gen; helper: scopelib (above) on the module path; extra: other
        # modules there, by file name
        generators = []
        original = driver.Gen

        def make_generator():
            generator = original()
            generators.append(generator)
            return generator

        with tempfile.TemporaryDirectory() as tmp:
            if helper:
                Path(tmp, "scopelib.py").write_text(SCOPELIB)
            for name, text in (extra or {}).items():
                Path(tmp, name).write_text(text)
            with patch.object(driver, "Gen", make_generator):
                ir = driver.compile_program("identity_scope_probe.py", source, [tmp, str(ROOT / "lib")], "")
        return ir, generators

    def main_functions(self, generator, ir):
        # the IR of the functions of the main program's own code
        mine = {f.f.ll for f in generator.fns if f.f.mod == ""}
        return {k: v for k, v in functions(ir).items() if k in mine}

    def test_programs_without_dynamic_any_track_nothing(self):
        ir, generators = self.compile(COUNTER, helper=False)
        self.assertEqual(len(generators), 1)
        self.assertIn("%C.Counter = type {i64, i64}", ir)
        mine = self.main_functions(generators[-1], ir)
        self.assertIn("@m.Counter.step", mine)
        for name, body in mine.items():
            with self.subTest(function=name):
                self.assertIsNone(BOXING.search(body))

    def test_importing_tomllib_tracks_every_module_in_one_pass(self):
        # (the main program does not opt in; before #1942 its code tracked nothing and its numbers
        # crossed into tomllib's by value)
        source = "import tomllib\n" + COUNTER + "print(len(tomllib.loads('a = 1')))\n"
        ir, generators = self.compile(source, helper=False)
        self.assertEqual(len(generators), 1)
        self.assertIn("%C.Counter = type {i64, i64, ptr, ptr}", ir)
        opted, _ = self.compile("# pystachy: dynamic-any\n" + COUNTER, helper=False)
        self.assertIn("%C.Counter = type {i64, i64, ptr, ptr}", opted)

    def test_static_marker_preserves_numeric_identity_ir(self):
        # No source-level Any here. The marker must leave companion slots, calls
        # and allocations unchanged, including those of optional and joined values.
        source = """import scopelib

def echo(n: int) -> int:
    return n

def show(x: float | None, y: int | str, flag: bool) -> None:
    chosen = 1234 if flag else 9999
    values: list[float | None] = [x, None]
    copy = y
    print(chosen, values.count(x), copy)

print(echo(1234))
show(float("nan"), 1000, True)
show(None, "a", False)
"""
        for setting in ["", "# pystachy: python-int"]:
            with self.subTest(setting=setting):
                body = "\n" + setting + "\n" + source + COUNTER
                plain, passes = self.compile(body)
                marked, generators = self.compile("# pystachy: static" + body)
                self.assertEqual(len(generators), len(passes))
                self.assertEqual(plain, marked)

    def test_numbers_and_objects_keep_their_objects_in_one_pass(self):
        programs = [
            "import scopelib\nv = int('3000')\nscopelib.keep(v)\nscopelib.keep(v)\nprint(scopelib.same(scopelib.kept[0], scopelib.kept[1]))\n",
            "import scopelib\np = scopelib.make()\nprint(scopelib.same(p.a, p.a))\n",
            "import scopelib\ndef build(k: type[Exception], n: int) -> Exception:\n    return k(n)\n"
            "print(str(build(ValueError, int('1000'))))\n",
        ] + self.generator_crossings()
        for source in programs:
            with self.subTest(source=source.splitlines()[-1]):
                ir, generators = self.compile(source)
                self.assertEqual(len(generators), 1)
                self.assertTrue(ir)

    def test_identity_inert_marker_changes_nothing(self):
        helper = "def numeric(text: str) -> int:\n    return int(text)\n"
        source = "# pystachy: dynamic-any\nimport inertlib\nprint(inertlib.numeric('1000'))\n"
        plain, _ = self.compile(source, helper=False, extra={"inertlib.py": helper})
        marked, generators = self.compile(source, helper=False, extra={"inertlib.py": "# pystachy: identity-inert\n" + helper})
        self.assertEqual(len(generators), 1)
        self.assertEqual(plain, marked)

    def generator_crossings(self):
        # a numeric generator of the main program's code reaching scopelib's, which tracks
        # identity: typed, as an Any value, and nested in another generator
        source = """from typing import Iterator
import scopelib

def values() -> Iterator[float]:
    value = float("nan")
    yield value
    yield value

def outer() -> Iterator[Iterator[float]]:
    yield values()

def count() -> Iterator[int]:
    yield int("1000")
"""
        return [source + body for body in ["scopelib.keep(values())\n", "scopelib.keep(outer())\n",
                                           "print(scopelib.first(count()))\n"]]

    def promises(self, generator, ir):
        # the promise size of each generator function of the main program's own code
        found = {}
        for name, body in self.main_functions(generator, ir).items():
            m = re.search(r"%coro\.promise = alloca \[(\d+) x i64\]", body)
            if m:
                found[name] = int(m.group(1))
        return found

    def test_generators_have_the_companion_word(self):
        # In a program that uses dynamic Any, a numeric generator's promise has a word for its
        # item's companion; a program without dynamic Any has none (negative control)
        source = self.generator_crossings()[0]
        ir, generators = self.compile(source)
        tracked = self.promises(generators[0], ir)
        self.assertTrue(tracked)
        with patch.object(lowering, "dynamic_program", lambda: False):
            plain, generators = self.compile(source)
        untracked = self.promises(generators[0], plain)
        self.assertEqual(sorted(untracked), sorted(tracked))
        self.assertTrue(all(untracked[k] == tracked[k] - 1 for k in untracked), (untracked, tracked))

    def test_percent_padding_limits_numeric_boxes(self):
        source = 'from _pystachy_percent import percent_format\nprint(percent_format("%+08d", 7))\n'
        ir, _ = self.compile(source, helper=False)
        bodies = functions(ir)
        output = bodies["@f._pystachy_percent$_output"]
        # The settings can still acquire companions as they enter the typed helper.
        self.assertLessEqual(len(BOXING.findall(output)), 3)
        padding = bodies["@f._pystachy_percent$_pad_output"]
        self.assertLessEqual(len(BOXING.findall(padding)), 2)

    def test_typed_json_container_delimiters_do_not_repeat_byte_reads(self):
        ir, _ = self.compile(
            'import json\nprint(json.dumps(json.loads(\'[1,2,{"a":3,"b":4}]\')))\n',
            helper=False,
        )
        bodies = functions(ir)
        # Initial close, loop delimiter, trailing close; an object additionally
        # reads the opening key quote and colon. Re-reading the loop delimiter
        # adds one bytes_get to each function and regresses the broad JSON probe.
        for method, limit in [("array", 3), ("object", 5)]:
            with self.subTest(method=method):
                symbol = "@m.json$_Parser." + method
                # (the parser's methods are closed recursion: each body is @r.<its symbol>, and
                # its symbol a wrapper that passes the depth along, docs/internals.md#native-recursion-depth)
                body = bodies.get("@r." + symbol[1:], bodies[symbol])
                self.assertGreater(body.count("@pys_bytes_get("), 0)
                self.assertLessEqual(body.count("@pys_bytes_get("), limit)

    def test_observed_any_json_does_not_reenter_typed_container_decoder(self):
        source = (ROOT / "bench/smoke/json_decode_any.py").read_text()
        ir, generations = self.compile(source, helper=False)
        self.assertEqual(len(generations), 1)
        names = functions(ir)
        self.assertIn("@m.json$_Parser.scalar_value", names)
        # Falling back through value() reaches typed recursive array/object code,
        # preventing inlining even though this consumer needs Any containers only.
        for method in ["value", "array", "object"]:
            self.assertNotIn("@m.json$_Parser." + method, names)


if __name__ == "__main__":
    unittest.main()
