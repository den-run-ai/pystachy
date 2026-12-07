"""Numeric identity tracking stays inside the modules that can observe it (#969).

A program that does not opt in to dynamic Any but imports a module that does (tomllib) keeps
its own classes' layouts and its functions' code: no companion boxes, box slots or boxing calls.
Numbers, objects, functions, containers and generators cross into tracking code by value, in
one pass: a numeric generator's promise has room for an item's companion in every module, which
code that does not track identity leaves null. A call of an exception class value with a number
in that code still makes the compiler start again with every module tracking identity, which must
give the same IR as tracking from the start (docs/dynamic-any.md#identity-scope).
"""
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.pystachy_compiler import driver, gen, lowering  # noqa: E402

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
    def compile(self, source, helper=True, full=False):
        # the IR and every pass's Gen; helper: scopelib (above) on the module path; full: track
        # identity everywhere from the start
        generators = []
        original = driver.Gen

        def make_generator():
            generator = original()
            generators.append(generator)
            return generator

        def no_split(self, mods):
            self.idoff = {}

        with tempfile.TemporaryDirectory() as tmp:
            if helper:
                Path(tmp, "scopelib.py").write_text(SCOPELIB)
            with patch.object(driver, "Gen", make_generator):
                if full:
                    with patch.object(gen, "dynamic_identity_modules", no_split):
                        ir = driver.compile_program("identity_scope_probe.py", source, [tmp, str(ROOT / "lib")], "")
                else:
                    ir = driver.compile_program("identity_scope_probe.py", source, [tmp, str(ROOT / "lib")], "")
        return ir, generators

    def main_functions(self, generator, ir):
        # the IR of the functions of the main program's own code
        mine = {f.f.ll for f in generator.fns if generator.fn_home(f.f) == ""}
        return {k: v for k, v in functions(ir).items() if k in mine}

    def test_importing_tomllib_keeps_typed_layout_and_code(self):
        plain, _ = self.compile(COUNTER, helper=False)
        ir, generators = self.compile("import tomllib\n" + COUNTER + "print(len(tomllib.loads('a = 1')))\n", helper=False)
        final = generators[-1]
        self.assertEqual(final.idevent, "")
        self.assertIn("", final.idoff)
        self.assertNotIn("tomllib._parser", final.idoff)
        self.assertIn("%C.Counter = type {i64, i64}", plain)
        self.assertIn("%C.Counter = type {i64, i64}", ir)
        mine = self.main_functions(final, ir)
        self.assertIn("@m.Counter.step", mine)
        for name, body in mine.items():
            with self.subTest(function=name):
                self.assertIsNone(BOXING.search(body))
                self.assertNotIn(".box.", body)
                self.assertNotIn(".boxgen.", body)
        # (tomllib's own code still tracks identity)
        self.assertIn("call ptr @pys_dyn_int_box", ir)

    def test_local_numeric_generator_keeps_identity_isolation(self):
        source = """from typing import Iterator
import scopelib
class Box:
    def __init__(self, value: float) -> None:
        self.value = value

def values() -> Iterator[float]:
    value = float("1.25")
    yield value
    yield value

print(Box(float("2.5")).value)
for value in values():
    print(value)
scopelib.keep("only a string crosses")
"""
        ir, generations = self.compile(source)
        self.assertEqual([g.idevent for g in generations], [""])
        self.assertIn("", generations[-1].idoff)
        self.assertIn("%C.Box = type {double}", ir)
        for name, body in self.main_functions(generations[-1], ir).items():
            with self.subTest(function=name):
                self.assertIsNone(BOXING.search(body))
                self.assertNotIn(".box.", body)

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

    def test_generators_cross_by_value_with_one_promise_layout(self):
        # Code that does not track identity gives its numeric generators the promise of code that
        # does, with the companion's word left null, so tracking code that iterates one reads it
        for source in self.generator_crossings():
            with self.subTest(source=source.splitlines()[-1]):
                ir, generations = self.compile(source)
                self.assertEqual([g.idevent for g in generations], [""])
                self.assertIn("", generations[0].idoff)
                forced, full = self.compile(source, full=True)
                split = self.promises(generations[0], ir)
                self.assertTrue(split)
                self.assertEqual(split, self.promises(full[0], forced))

    def test_promise_layout_negative_control(self):
        # (with the layout of before, by whether the generator's own code tracks identity, the
        # main program's promises would lack the word that tracking code reads)
        source = self.generator_crossings()[0]
        forced, full = self.compile(source, full=True)
        tracked = self.promises(full[0], forced)
        with patch.object(lowering, "dynamic_program", lambda: False):
            ir, generations = self.compile(source)
        self.assertEqual([g.idevent for g in generations], [""])
        split = self.promises(generations[0], ir)
        self.assertEqual(sorted(split), sorted(tracked))
        self.assertTrue(all(split[k] == tracked[k] - 1 for k in split), (split, tracked))

    def test_percent_padding_limits_numeric_boxes(self):
        source = 'from _pystachy_percent import percent_format\nprint(percent_format("%+08d", 7))\n'
        ir, _ = self.compile(source, helper=False)
        bodies = functions(ir)
        output = bodies["@f._pystachy_percent$_output"]
        # The settings can still acquire companions as they enter the typed helper.
        self.assertLessEqual(len(BOXING.findall(output)), 3)
        padding = bodies["@f._pystachy_percent$_pad_output"]
        self.assertLessEqual(len(BOXING.findall(padding)), 2)

    def test_tomllib_flags_keep_typed_private_storage(self):
        source = 'import tomllib\nprint(tomllib.loads("a.b = 1\\na.c = 2\\n[x]\\ny = 3"))\n'
        ir, generations = self.compile(source, helper=False)
        final = generations[-1]
        self.assertEqual([g.idevent for g in generations], [""])
        # The document remains dynamic; only the closed private flag tree is typed.
        # Its imported regex/date dependencies still follow the existing identity scope.
        for module in ["tomllib._parser", "tomllib._re", "re", "datetime"]:
            self.assertNotIn(module, final.idoff)
        flags = final.classes["tomllib$_parser$Flags"]
        tree = flags.ftypes["_flags"]
        self.assertRegex(tree, r"^dict\[str,[^\[\],]+\]$")
        entry_name = tree[len("dict[str,"):-1]
        entry = final.classes[entry_name]
        self.assertEqual(entry.ftypes["nested"], tree)
        self.assertEqual(entry.ftypes["flags"], "set[int]")
        self.assertEqual(entry.ftypes["recursive_flags"], "set[int]")
        bodies = functions(ir)
        private = {fn.f.ll: bodies[fn.f.ll] for fn in final.fns
                   if fn.f.cls in [flags.name, entry_name]}
        for method in ["set", "is_", "unset_all", "finalize_pending"]:
            self.assertIn("@m.tomllib$_parser$Flags." + method, private)
        calls = []
        for name, body in private.items():
            with self.subTest(function=name):
                dynamic = re.findall(r"\b(?:call|invoke) [^\n]*?@(pys_dyn_\w+|dyn\.[^(]+)\(", body)
                # No private container boxing, dynamic lookup or dispatch. A pending
                # tuple's int may still acquire one numeric companion when unpacked.
                self.assertLessEqual(set(dynamic), {"pys_dyn_int_box"})
                calls.extend(dynamic)
        self.assertLessEqual(len(calls), 1)

    def test_tomllib_numeric_callback_crosses_by_value(self):
        source = '''import tomllib
number = float("123.5")
def reuse_float(text: str) -> float:
    return number
result = tomllib.loads("value = 123.5", parse_float=reuse_float)
print(result["value"] is number)
'''
        _, generations = self.compile(source, helper=False)
        # The caller's number crosses into tomllib by value, in one pass (a new object there,
        # tests/deviations/lib_tomllib_typed_callback.py); the result stays dynamic.
        self.assertEqual([g.idevent for g in generations], [""])
        self.assertIn("", generations[-1].idoff)
        number_functions = [fn.f for fn in generations[-1].fns
                            if fn.f.ll == "@f.tomllib$_re$match_to_number"]
        self.assertEqual(len(number_functions), 1)
        self.assertEqual(number_functions[0].ret, "dyn")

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

    def test_identity_free_exchanges_keep_the_split(self):
        programs = [
            "import scopelib\nt = scopelib.table('5000')\nprint(scopelib.same(t['a'], t['b']))\n",
            "import scopelib\nt = scopelib.table('5000')\na = t['a']\nprint(scopelib.same(a, t['b']))\n",
            "import scopelib\nprint(scopelib.call(lambda s: s + '!', 'x'))\n",
            "import scopelib\nn = scopelib.LIMIT + 1\nprint(n, scopelib.table('7')['a'])\n",
            "import scopelib\nscopelib.keep('text')\nscopelib.keep(1000)\nprint(len(scopelib.kept))\n",
        ]
        for source in programs:
            with self.subTest(source=source):
                _, generators = self.compile(source)
                self.assertEqual([g.idevent for g in generators], [""])
                self.assertIn("", generators[0].idoff)

    def test_typed_field_copies_do_not_start_lazy_identity_tracking(self):
        source = """import scopelib
class Cursor:
    def __init__(self) -> None:
        self.pos = 1000

    def step(self, text: str) -> int:
        i = self.pos
        i += len(text)
        self.pos = i
        return i

c = Cursor()
print(c.step('abc'), c.pos)
"""
        ir, generators = self.compile(source)
        final = generators[-1]
        self.assertEqual([g.idevent for g in generators], [""])
        self.assertIn("", final.idoff)
        for fn in final.fns:
            if final.fn_home(fn.f) == "":
                self.assertEqual(fn.build.lazyflag, {})
                self.assertEqual(fn.build.lazybit, {})
        for body in self.main_functions(final, ir).values():
            self.assertIsNone(BOXING.search(body))
            self.assertNotIn(".box.", body)
        # The same read/write-back shape still uses main's field-sharing optimization
        # in a module that tracks identity, rather than disabling that optimization.
        _, tracked = self.compile("# pystachy: dynamic-any\n" + source)
        self.assertTrue(any(fn.build.lazyflag for fn in tracked[-1].fns if fn.f.ll == "@m.Cursor.step"))

    def test_promoting_literals_and_chained_stores_follow_identity_scope(self):
        source = """# pystachy: python-int
import scopelib
literal = 3000
left = right = int('4000')
print(literal, left, right)
"""
        ir, generators = self.compile(source)
        final = generators[-1]
        self.assertEqual([g.idevent for g in generators], [""])
        self.assertIn("", final.idoff)
        self.assertNotIn("@dbi.$3000", ir)
        self.assertNotIn("@g.left.box", ir)
        self.assertNotIn("@g.right.box", ir)
        for body in self.main_functions(final, ir).values():
            self.assertIsNone(BOXING.search(body))
            self.assertNotIn(".box.", body)
        # (made Any values, they cross by value: the main program's variables keep no boxes)
        crossed = source + "scopelib.keep(left)\nscopelib.keep(right)\nscopelib.keep(literal)\n"
        ir, generators = self.compile(crossed)
        self.assertEqual([g.idevent for g in generators], [""])
        self.assertIn("", generators[-1].idoff)
        self.assertNotIn("@g.left.box", ir)
        self.assertNotIn("@g.right.box", ir)

    def test_numbers_and_objects_cross_by_value(self):
        # Each crossing alone: a number, an object, a function, a field or a generator of the code
        # that does not track identity reaching code that does, or the reverse, in one pass that
        # keeps the split
        programs = [
            "n = int('1000')\nscopelib.keep(n)\n",
            "def f(x: int) -> None:\n    scopelib.keep(x)\nf(1000)\n",
            "n = int('7')\nprint(scopelib.half(n))\n",
            "class B:\n    def __init__(self) -> None:\n        self.n = 1\nscopelib.keep(B())\n",
            "p = scopelib.Pair(5)\nprint(p.a)\n",
            "p = scopelib.make()\nprint(p.a)\n",
            "t = scopelib.table('5')\nn: int = t['a']\nscopelib.keep(n)\n",
            "scopelib.LIMIT = int('5')\n",
            "print(scopelib.call(lambda s: len(s), 'x'))\n",
            "def f(x: int) -> int:\n    return x\nscopelib.keep(f)\n",
            "print(scopelib.total([int('1000')]))\n",
            "def g():\n    yield int('1000')\nprint(scopelib.first(g()))\n",
            "def g():\n    yield int('1000')\nscopelib.keep(g())\n",
        ]
        for body in programs:
            with self.subTest(body=body):
                _, generators = self.compile("import scopelib\n" + body)
                self.assertEqual([g.idevent for g in generators], [""])
                self.assertIn("", generators[0].idoff)
                self.assertNotIn("scopelib", generators[0].idoff)

    def test_exception_class_value_calls_track_identity_everywhere(self):
        # an exception class value, which may be one of tracking code's classes, called with a
        # number in code that does not track identity
        body = "def build(k: type[Exception], n: int) -> Exception:\n    return k(n)\nprint(str(build(ValueError, int('1000'))))\n"
        _, generators = self.compile("import scopelib\n" + body)
        self.assertEqual(len(generators), 2)
        self.assertEqual(generators[0].idevent, "call of an exception class value")
        self.assertTrue(generators[1].idfull)
        self.assertEqual(generators[1].idoff, {})

    def test_fallback_compiles_as_full_tracking_does(self):
        source = ("import scopelib\n" + COUNTER + "def build(k: type[Exception], n: int) -> Exception:\n"
                  "    return k(n)\nprint(str(build(ValueError, c.pos)))\n")
        ir, generators = self.compile(source)
        self.assertTrue(generators[-1].idfull)
        full, _ = self.compile(source, full=True)
        self.assertEqual(ir, full)
        self.assertIn("%C.Counter = type {i64, i64, ptr, ptr}", ir)

    def test_programs_that_opt_in_track_identity_everywhere(self):
        ir, generators = self.compile("# pystachy: dynamic-any\n" + COUNTER)
        self.assertEqual([g.idoff for g in generators], [{}])
        self.assertIn("%C.Counter = type {i64, i64, ptr, ptr}", ir)


INERTLIB = """# pystachy: identity-inert
type Value = None | bool | int | str | list[Value] | dict[str, Value]
LIMIT = 1000

class Cursor:
    def __init__(self, text: str) -> None:
        self.pos = len(text)

    def step(self, text: str) -> str:
        i = self.pos
        i += len(text)
        self.pos = i
        return str(i)

    def number(self) -> int:
        return self.pos

def make(text: str) -> Cursor:
    return Cursor(text)

def decode(text: str) -> Value:
    n = int(text)
    return {"value": n, "again": n}

def sequence(text: str) -> list[int]:
    n = int(text)
    return [n, n]

def numeric(text: str) -> int:
    return int(text)

def same(text: str) -> str:
    return text
"""
# Numbers in value position (a call's argument or result, a fixed tuple's item) and storage
# that keeps their companions (a list, a runtime-length tuple, a dict).
CROSSINGS = INERTLIB + """
def scalar(text: str) -> int | str:
    return int(text)

def optional(x: int | None) -> int | None:
    return x

def pair(text: str) -> tuple[str, int]:
    return text, int(text)

def total(xs: list[int]) -> int:
    return len(xs)

def spread(text: str) -> tuple[int, ...]:
    return tuple([int(text)])

def table(text: str) -> dict[str, int]:
    return {text: int(text)}
"""
# A hinted module passing an optional number to a tracking function whose parameter later
# takes an Any value: that parameter's dynamic slot starts from the number (dyn_widen).
TRACKDEP = """# pystachy: dynamic-any
from typing import Any
BOX: list[Any] = ["text"]

def widen(x, replace: bool):
    if replace:
        x = BOX[0]
    return x
"""
INERTCALLER = """# pystachy: identity-inert
import trackdep

def run(text: str) -> str:
    n: int | None = int(text) if text.isdigit() else None
    return str(trackdep.widen(n, False))
"""


class IdentityInertTests(unittest.TestCase):
    def compile(self, source, helper=INERTLIB, hints=True, extra=None):
        # extra: other modules on the module path, by file name
        generators = []
        original = driver.Gen
        original_scope = gen.dynamic_identity_modules

        def make_generator():
            generator = original()
            generators.append(generator)
            return generator

        def scope(generator, mods):
            if not hints:
                generator.idtry = False
            original_scope(generator, mods)

        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "inertlib.py").write_text(helper)
            for name, text in (extra or {}).items():
                Path(tmp, name).write_text(text)
            with patch.object(driver, "Gen", make_generator), patch.object(gen, "dynamic_identity_modules", scope):
                ir = driver.compile_program("identity_inert_probe.py", source, [tmp, str(ROOT / "lib")], "")
        return ir, generators

    def test_recursive_values_and_typed_handles_keep_the_hint(self):
        source = """# pystachy: dynamic-any
import inertlib
p = inertlib.make('abc')
print(p.step('def'), inertlib.decode('1000'))
"""
        ir, generations = self.compile(source)
        self.assertEqual([g.idevent for g in generations], [""])
        self.assertEqual(generations[-1].idhint, {"inertlib": True})
        self.assertIn("%C.inertlib$Cursor = type {i64}", ir)
        for fn in generations[-1].fns:
            if generations[-1].fn_home(fn.f) == "inertlib":
                self.assertIsNone(BOXING.search(functions(ir)[fn.f.ll]))
        baseline, _ = self.compile(source, hints=False)
        self.assertIn("%C.inertlib$Cursor = type {i64, ptr}", baseline)

    def test_arithmetic_arguments_cross_by_value(self):
        source = "# pystachy: dynamic-any\nimport inertlib\nprint(inertlib.mandel(5, 3, 12))\n"
        helper = "# pystachy: identity-inert\n" + (ROOT / "bench/mandel.py").read_text().split("img = mandel")[0]
        ir, generations = self.compile(source, helper)
        self.assertEqual([g.idevent for g in generations], [""])
        self.assertIn("inertlib", generations[-1].idhint)
        kernel = "@f.inertlib$mandel"
        self.assertIsNone(BOXING.search(functions(ir)[kernel]))
        baseline, _ = self.compile(source, helper, hints=False)
        self.assertIn("@pys_dyn_float_box(", functions(baseline)[kernel])

    def test_observed_inputs_cross_by_value(self):
        # (a hinted function may do anything with a number it was given: the number is a new
        # object there, docs/dynamic-any.md#the-identity-inert-hint)
        source = "# pystachy: dynamic-any\nimport inertlib\nprint(inertlib.check(float('nan')))\n"
        prelude = "# pystachy: identity-inert\n"
        cases = [
            ("", "y = x\n    return bool(y)"),
            ("", "return x in (x,)"),
            ("", "return bool(+x)"),
            ("def observe(a: float) -> bool:\n    return a > 0\n", "return observe(x)"),
            ("saved = 1.5\n", "global saved\n    saved = x\n    return True"),
            ("", "def capture() -> float:\n        return x\n    return capture() > 0"),
            ("class Peer:\n    def __eq__(self, y: float) -> bool:\n        return y > 0\n", "return Peer() == x"),
        ]
        for extra, body in cases:
            with self.subTest(body=body):
                helper = prelude + extra + "def check(x: float) -> bool:\n    " + body + "\n"
                ir, generations = self.compile(source, helper)
                self.assertEqual([g.idevent for g in generations], [""])
                self.assertIn("inertlib", generations[-1].idhint)
                self.assertIsNone(BOXING.search(functions(ir)["@f.inertlib$check"]))

    def test_json_keeps_typed_parser_without_numeric_companions(self):
        source = (ROOT / "bench/pyperformance/json_loads.py").read_text()
        ir, generations = self.compile(source)
        self.assertEqual([g.idevent for g in generations], [""])
        self.assertIn("json", generations[-1].idhint)
        self.assertIn("%C.json$_Parser = type {ptr, i1, ptr, i1, i1, i64, i64, i64, i64, ptr, ptr}", ir)
        for fn in generations[-1].fns:
            if generations[-1].fn_home(fn.f) == "json":
                self.assertIsNone(BOXING.search(functions(ir)[fn.f.ll]), fn.f.ll)
        # Scanner categories must not add generic string equality or bytes indexing
        # to each decoded value: both erased identity savings in an Any consumer.
        for name, body in functions(ir).items():
            if name.startswith("@f._pystachy_json_any$_value"):
                self.assertNotIn("@pys_eq(", body)
                self.assertNotIn("@pys_bytes_get(", body)
        baseline, _ = self.compile(source, hints=False)
        self.assertIn("%C.json$_Parser = type {ptr, i1, ptr, i1, i1, i64, i64, i64, i64, ptr, ptr, ptr, ptr, ptr, ptr}", baseline)

    def test_observed_any_json_does_not_reenter_typed_container_decoder(self):
        source = (ROOT / "bench/smoke/json_decode_any.py").read_text()
        ir, generations = self.compile(source)
        self.assertEqual([g.idevent for g in generations], [""])
        self.assertIn("json", generations[-1].idhint)
        names = functions(ir)
        self.assertIn("@m.json$_Parser.scalar_value", names)
        # Falling back through value() reaches typed recursive array/object code,
        # preventing inlining even though this consumer needs Any containers only.
        for method in ["value", "array", "object"]:
            self.assertNotIn("@m.json$_Parser." + method, names)

    def test_numbers_cross_by_value_and_keep_the_hint(self):
        programs = [
            "print(inertlib.numeric('1000'))\n",
            "print(inertlib.scalar('1000'), inertlib.optional(int('1000')), inertlib.pair('1000'))\n",
            "print(inertlib.LIMIT)\n",
            "inertlib.LIMIT = int('2000')\nprint(inertlib.LIMIT)\n",
            "p = inertlib.make('abc')\nprint(p.pos)\n",
            "p = inertlib.make('abc')\np.pos = int('2000')\nprint(p.step('x'))\n",
            "p = inertlib.make('abc')\nprint(getattr(p, 'pos'))\n",
            "p = inertlib.make('abc')\nprint(dict(vars(p)))\n",
            "p: Any = inertlib.make('abc')\nprint(p.pos)\n",
            "f: Any = inertlib.same\nprint(f('x'))\n",
            "p = inertlib.make('abc')\nn = int('5')\nprint(p.step('x'), p.pos + n, inertlib.numeric(str(p.pos)))\n",
        ]
        for body in programs:
            source = "# pystachy: dynamic-any\nfrom typing import Any\nimport inertlib\n" + body
            with self.subTest(body=body):
                ir, generations = self.compile(source, helper=CROSSINGS)
                self.assertEqual([g.idevent for g in generations], [""])
                self.assertEqual(generations[-1].idhint, {"inertlib": True})
                self.assertIn("%C.inertlib$Cursor = type {i64}", ir)
                for fn in generations[-1].fns:
                    if generations[-1].fn_home(fn.f) == "inertlib":
                        self.assertIsNone(BOXING.search(functions(ir)[fn.f.ll]), fn.f.ll)

    def test_number_storage_restores_the_unhinted_ir(self):
        programs = [
            "print(inertlib.sequence('1000'))\n",
            "print(inertlib.total([1, 2]))\n",
            "print(inertlib.spread('1000'))\n",
            "print(inertlib.table('1000'))\n",
            "class Child(inertlib.Cursor):\n    pass\np = Child('abc')\nprint(p.step('d'))\n",
        ]
        for body in programs:
            source = "# pystachy: dynamic-any\nfrom typing import Any\nimport inertlib\n" + body
            with self.subTest(body=body):
                ir, generations = self.compile(source, helper=CROSSINGS)
                self.assertTrue(generations[0].idevent)
                self.assertFalse(generations[-1].idtry)
                self.assertFalse(generations[-1].idfull)
                self.assertEqual(generations[-1].idhint, {})
                baseline, _ = self.compile(source, helper=CROSSINGS, hints=False)
                self.assertEqual(ir, baseline)

    def test_json_numbers_keep_the_hint(self):
        # (raw_decode's tuple[JSONValue, int] and JSONDecodeError's int fields cross by value)
        source = ("# pystachy: dynamic-any\nimport json\nfrom typing import Any\n"
                  "value, end = json.JSONDecoder().raw_decode('[1, 2] tail')\nprint(value, end)\n"
                  "try:\n    json.loads('[1,')\nexcept json.JSONDecodeError as e:\n"
                  "    pos: Any = e.pos\n    print(pos, e.lineno, e.colno)\n")
        _, generations = self.compile(source)
        self.assertEqual([g.idevent for g in generations], [""])
        self.assertIn("json", generations[-1].idhint)

    def test_hinted_callers_optional_number_gets_its_box_at_entry(self):
        source = "# pystachy: dynamic-any\nimport inertlib\nprint(inertlib.run('1000'), inertlib.run(''))\n"
        ir, generations = self.compile(source, helper=INERTCALLER, extra={"trackdep.py": TRACKDEP})
        self.assertEqual([g.idevent for g in generations], [""])
        self.assertIn("inertlib", generations[-1].idhint)
        widened = [body for name, body in functions(ir).items() if name.startswith("@f.trackdep$widen")]
        self.assertEqual(len(widened), 1)
        # (the hinted caller passes no companion; the parameter's slot boxes the number instead)
        self.assertRegex(widened[0], r"icmp eq ptr %aid0, null")
        self.assertRegex(ir, r"call ptr @f\.trackdep\$widen[^(]*\(ptr %t\d+, i1 false, ptr null\)")

    def test_internal_numeric_lists_restore_identity_tracking(self):
        helper = INERTLIB + "\ndef observes() -> bool:\n    x = float('nan')\n    xs = [x]\n    return x in xs\n"
        source = "# pystachy: dynamic-any\nimport inertlib\nprint(inertlib.observes())\n"
        ir, generations = self.compile(source, helper=helper)
        self.assertEqual(generations[0].idevent, "numeric list in an identity-inert module")
        baseline, _ = self.compile(source, helper=helper, hints=False)
        self.assertEqual(ir, baseline)

    def test_feature_opt_ins_override_the_hint(self):
        source = "# pystachy: dynamic-any\nimport inertlib\nprint(inertlib.numeric('1000'))\n"
        for pragma in ["dynamic-any", "python-int"]:
            with self.subTest(pragma=pragma):
                _, generations = self.compile(source, helper="# pystachy: " + pragma + "\n" + INERTLIB)
                self.assertEqual([g.idevent for g in generations], [""])
                self.assertEqual(generations[-1].idhint, {})

    def test_crossing_guard_negative_control(self):
        # (without identity_call, the caller's list of numbers would cross and keep the hint)
        source = "# pystachy: dynamic-any\nimport inertlib\nprint(inertlib.total([1, 2]))\n"
        _, generations = self.compile(source, helper=CROSSINGS)
        self.assertEqual(generations[0].idevent, "hinted call of inertlib$total()")
        with patch.object(gen, "dynamic_identity_call", lambda self, f: None):
            _, generations = self.compile(source, helper=CROSSINGS)
        self.assertEqual([g.idevent for g in generations], [""])
        self.assertEqual(generations[-1].idhint, {"inertlib": True})

    def test_unhinted_crossings_skip_the_closure_without_hints(self):
        # A main program that does not opt in imports trackmod, which does and which imports the
        # hinted inertlib. main's call of an exception class value with a number is code of an
        # unhinted module, which the closure without hints splits alike: the driver tracks
        # identity everywhere at once (#1804). trackmod's call that inertlib's hint rejects still
        # tries that closure.
        trackmod = ("# pystachy: dynamic-any\nfrom typing import Any, Iterator\nimport inertlib\nkept: list[Any] = []\n\n"
                    "def keep(x: Any) -> None:\n    kept.append(x)\n\n"
                    "def number(text: str) -> int:\n    return inertlib.sequence(text)[0]\n\n"
                    "def first(it: Iterator[int]) -> int:\n    return next(it)\n")
        cases = [
            ("def build(k: type[Exception], n: int) -> Exception:\n    return k(n)\nprint(str(build(ValueError, int('1000'))))\n",
             "call of an exception class value", [(True, False), (True, True)]),
            ("print(trackmod.number('1000'))\n", "hinted call of inertlib$sequence()", [(True, False), (False, False)]),
        ]
        for body, why, tiers in cases:
            with self.subTest(body=body):
                ir, generators = self.compile("import trackmod\n" + body, extra={"trackmod.py": trackmod})
                self.assertEqual(generators[0].idevent, why)
                self.assertEqual([(g.idtry, g.idfull) for g in generators], tiers)
                self.assertTrue(ir)

if __name__ == "__main__":
    unittest.main()
