"""The explicit JSON boundary builds typed values and rejects incomplete schemas.

Corpus programs compare native execution with the independent CPython twin. These
hosted checks cover admission, source preservation and absence of a generic tree.
They run in check-fast through its existing test_json*.py discovery.
"""
from contextlib import redirect_stderr
from dataclasses import dataclass, field
import importlib.util
from io import StringIO
import os
from pathlib import Path
from shutil import copytree
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.pystachy_compiler import diagnostics, json_schema
from src.pystachy_compiler.lexer import Lexer
from src.pystachy_compiler.parser import Parser


ROOT = Path(__file__).resolve().parents[1]
IMPORT = "from pystachy_json import decode\n"
RECORD = IMPORT + "from dataclasses import dataclass\n@dataclass\nclass Record:\n    count: int\n"
TWIN_SPEC = importlib.util.spec_from_file_location("json_schema_twin", ROOT / "lib/pystachy_json.py")
TWIN = importlib.util.module_from_spec(TWIN_SPEC)
TWIN_SPEC.loader.exec_module(TWIN)


def walk(node):
    yield node
    for child in node.kids:
        yield from walk(child)


def snapshot(node):
    return [(n.kind, n.s, n.line) for n in walk(node)]


class JsonSchemaTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(sys.setrecursionlimit, sys.getrecursionlimit())
        sys.setrecursionlimit(diagnostics.MAXNEST * 40)
        state = patch.multiple(diagnostics, SRC="schema.py", FILES=[], CAPTURE=False)
        state.start()
        self.addCleanup(state.stop)

    def lower(self, source):
        body = Parser(Lexer(source, 1).file()).module()
        json_schema.lower_json(body)
        return body

    def rejected(self, source, message):
        with redirect_stderr(StringIO()) as output, self.assertRaises(SystemExit) as caught:
            self.lower(source)
        self.assertEqual(caught.exception.code, 1)
        self.assertIn("typed JSON schema: ", output.getvalue())
        self.assertIn(message, output.getvalue())

    def compile(self, source, directory, search="", success=True, home=ROOT):
        program = directory / "program.py"
        program.write_text(source)
        env = {k: v for k, v in os.environ.items() if not k.startswith("PYSTACHY_")}
        env.update(PYSTACHY_HOME=str(home), PYSTACHY_PATH=str(search), PYSTACHY_IRCHECK="1")
        result = subprocess.run([sys.executable, str(ROOT / "pystachy.py"), "ir", str(program)],
                                env=env, capture_output=True, text=True, timeout=30)
        if success:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertEqual(result.returncode, 1, result.stderr)
        return result

    def test_record_and_text_evaluation_are_preserved(self):
        body = Parser(Lexer(RECORD + "value = decode(text(), Record)\n", 1).file()).module()
        record = body.kids[2]
        original = snapshot(record)
        text = body.kids[-1].kids[1].kids[1]
        json_schema.lower_json(body)
        self.assertIn(record, body.kids)
        self.assertEqual(snapshot(record), original)
        self.assertEqual(sum(n is text for n in walk(body)), 1)
        self.assertIs(body.kids[-1].kids[1].kids[1], text)
        constructors = [n for n in walk(body) if n.kind == "call" and n.kids[0].s == "Record"]
        self.assertEqual(len(constructors), 1)
        self.assertEqual(constructors[0].kids[1].s, "count")

    def test_native_ir_has_no_generic_json_tree(self):
        source = RECORD + 'value = decode(\'[ {"count": 7} ]\', list[Record])\nprint(value[0].count)\n'
        with TemporaryDirectory() as tmp:
            ir = self.compile(source, Path(tmp)).stdout
        self.assertTrue("@f._pys_json_read" in ir, "generated typed readers missing")
        self.assertTrue("@m.Record.__init__" in ir, "ordinary record construction missing")
        for forbidden in ("@f.json$loads", "@m.json$_Parser.value", "@m.json$_Parser.array", "@m.json$_Parser.object"):
            self.assertFalse(forbidden in ir, "generic tree builder emitted: " + forbidden)

    def test_aliases_shadowing_and_generated_name_collision(self):
        source = ("import pystachy_json as tj\nfrom pystachy_json import decode as read\n"
                  "_pys_json = 4\n"
                  "def local(read):\n    return read('text', 3)\n"
                  "print(read('true', bool), tj.decode('4', int))\n")
        body = self.lower(source)
        local = next(n for n in body.kids if n.kind == "def" and n.s == "local")
        self.assertIn("read", [n.kids[0].s for n in walk(local) if n.kind == "call"])
        self.assertTrue(any(n.kind == "def" and n.s == "_pys_json__decode0" for n in body.kids))

    def test_call_shape_and_binding_controls(self):
        for call in ("decode()", "decode('1')", "decode('1', int, 3)", "decode(text='1', schema=int)", "decode(*args)"):
            with self.subTest(call=call):
                self.rejected(IMPORT + call + "\n", "decode requires exactly text and a static schema, positionally")
        self.rejected(IMPORT + "alias = decode\n", "decode must be called directly")
        self.rejected(IMPORT + "decode = custom\n", "decoder imports cannot be rebound")
        self.rejected("import pystachy_json as tj, custom as tj\nvalue = tj.decode('1', int)\n", "decoder imports cannot be rebound")
        self.rejected(IMPORT + "int = custom\nvalue = decode('1', int)\n", "scalar schemas must name unshadowed builtins")
        self.rejected(IMPORT + "def f(int):\n    return decode('1', int)\n", "scalar schemas must name unshadowed builtins")
        self.rejected(IMPORT + "def f(schema):\n    return decode('1', schema)\n", "expected a scalar")
        self.rejected(IMPORT + "value = [decode('1', int) for x in range(2)]\n", "decode calls in classes, lambdas and comprehensions")

    def test_schema_boundaries(self):
        for schema, message in (("int | str", "only T | None"), ("None | None", "optional schemas require a non-None type"), ("dict[int, str]", "dictionary schemas"),
                                ("list[int, str]", "list schemas"), ("'int'", "quoted annotations"),
                                ("tuple[int, str]", "expected a scalar")):
            with self.subTest(schema=schema):
                self.rejected(IMPORT + "value = decode('null', " + schema + ")\n", message)
        variants = (
            ("@dataclass\nclass Record:\n    count: int = 1\n", "every field must be required"),
            ("@dataclass\nclass Record:\n    count: int\n    def __post_init__(self):\n        pass\n", "custom construction"),
            ("@dataclass(init=False)\nclass Record:\n    count: int\n", "generated dataclass initializer"),
            ("@dataclass\nclass Record(Base):\n    count: int\n", "inherited records"),
            ("@dataclass\nclass Record:\n    next: Record | None\n", "recursive records"),
            ("@dataclass\nclass Record:\n    count: int\n    count: int\n", "private or repeated fields"),
            ("@dataclass\nclass Record:\n    __secret: int\n", "private or repeated fields"),
            ("@dataclass\nclass Record:\n    count: int\n    def count(self):\n        return 1\n", "field and method names cannot overlap"),
            ("@dataclass\nclass Record:\n    def count(self):\n        return 1\n    count: int\n", "field and method names cannot overlap"),
        )
        for declaration, message in variants:
            with self.subTest(declaration=declaration):
                self.rejected(IMPORT + "from dataclasses import dataclass\n" + declaration + "value = decode('{}', Record)\n", message)
        self.rejected(IMPORT + "from dataclasses import dataclass\ndef load():\n    return decode('{}', Record)\n@dataclass\nclass Record:\n    count: int\n", "record declarations must precede")

    def test_field_annotation_must_not_resolve_to_a_class_member(self):
        prefix = IMPORT + "from dataclasses import dataclass\n@dataclass\nclass Row:\n"
        for future in ("", "from __future__ import annotations\n"):
            for decl in ("    def int(self):\n        return 2\n    x: int\n", "    x: int\n    def int(self):\n        return 2\n"):
                with self.subTest(future=future, decl=decl):
                    self.rejected(future + prefix + decl + "print(decode('{}', Row))\n", "scalar schemas must name unshadowed builtins")
        # An unrelated method is harmless in either order.
        self.lower(prefix + "    def twice(self):\n        return self.x * 2\n    x: int\nprint(decode('{}', Row))\n")

    def test_schema_depth_is_bounded_before_codegen(self):
        self.rejected(IMPORT + "value = decode('[]', " + "list[" * 65 + "int" + "]" * 65 + ")\n", "schema nesting exceeds 64")

    def test_unrelated_builtin_rebinding_does_not_change_generated_calls(self):
        # Only the builtin names in the requested schema have to be unshadowed.
        with TemporaryDirectory() as tmp:
            self.compile(IMPORT + "def repr(x):\n    return 'wrong'\nstr = 1\nint = 2\nprint(decode('true', bool))\n", Path(tmp))

    def test_user_module_wins_over_bundled_decoder(self):
        for search in (False, True):
            with self.subTest(search=search), TemporaryDirectory() as tmp:
                directory = Path(tmp)
                modules = directory / "modules" if search else directory
                modules.mkdir(exist_ok=True)
                (modules / "pystachy_json.py").write_text("def decode(text: str, schema: int) -> int:\n    return schema + 42\n")
                result = self.compile(IMPORT + "print(decode('local', 1))\n", directory, modules if search else "")
                self.assertNotIn("_pystachy_json_schema", result.stdout)

    def test_corpus_programs_use_the_decoder_from_the_active_native_home(self):
        # Sanitizer and Python-free verification copy the shipped library. A corpus
        # .path is used by *both* record.sh and run.sh: pointing it at the checkout's
        # CPython twin would mask the selected native home's decoder.
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            home = directory / "home"
            copytree(ROOT / "lib", home / "lib")
            for fixture in sorted((ROOT / "tests/programs/library").glob("typed_json_*.py")):
                with self.subTest(fixture=fixture.name):
                    search = ""
                    if fixture.with_suffix(".path").exists():
                        search = subprocess.check_output(
                            ["sh", "tests/prepare_path.sh", str(fixture), str(directory)], cwd=ROOT, text=True,
                        ).strip()
                        search = ROOT / search
                    result = self.compile(fixture.read_text(), directory, search, home=home)
                    self.assertTrue("@m._pystachy_json_schema$_Reader." in result.stdout,
                                    "fixture did not compile the private native reader")
            # Even in a private home, a real user module must keep its semantics.
            (directory / "pystachy_json.py").write_text("def decode(text: str, schema: int) -> int:\n    return schema + 42\n")
            result = self.compile(IMPORT + "print(decode('local', 1))\n", directory, home=home)
            self.assertNotIn("_pystachy_json_schema", result.stdout)

    def test_local_import_reports_the_static_boundary(self):
        for search in ("", ROOT / "tools/rt_cpython"):
            with self.subTest(search=search), TemporaryDirectory() as tmp:
                result = self.compile("def load():\n    from pystachy_json import decode\n    return decode('1', int)\nprint(load())\n", Path(tmp), search, success=False)
            self.assertIn("typed JSON schema: use a module-level decoder import", result.stderr)

    def test_shadowed_parser_helpers_are_not_used_for_native_decoding(self):
        for name in ("json", "_pystachy_json_schema"):
            with self.subTest(name=name), TemporaryDirectory() as tmp:
                directory = Path(tmp)
                (directory / (name + ".py")).write_text("sentinel = 1\n")
                result = self.compile(IMPORT + "print(decode('1', int))\n", directory, success=False)
                self.assertIn("decode requires the shipped " + name + " module", result.stderr)

    def test_corpus_rejections_are_diagnostics_not_crashes(self):
        with TemporaryDirectory() as tmp:
            for fixture in sorted((ROOT / "tests/errors/library").glob("typed_json_*.py")):
                with self.subTest(fixture=fixture.name):
                    source = fixture.read_text()
                    result = self.compile(source, Path(tmp), success=False)
                    self.assertEqual(len(result.stderr.splitlines()), 1)
                    self.assertIn(source.splitlines()[0].removeprefix("# error: "), result.stderr)


class JsonTwinTests(unittest.TestCase):
    def test_twin_can_materialize_the_two_native_null_only_storage_exclusions(self):
        @dataclass
        class Record:
            value: None

        self.assertEqual(TWIN.decode('[null,null]', list[None]), [None, None])
        self.assertEqual(TWIN.decode('{"value":null}', Record), Record(None))

    def test_scalar_scanner_never_receives_a_container(self):
        import json

        original = json.JSONDecoder.raw_decode
        scanned = []

        def scanner(decoder, text, index=0):
            scanned.append(text[index])
            return original(decoder, text, index)

        with patch.object(json, "loads", side_effect=AssertionError("generic tree decoded")), \
                patch.object(json.JSONDecoder, "raw_decode", scanner):
            value = TWIN.decode('{"é":["hello","world"],"empty":[]}', dict[str, list[str]])
        self.assertEqual(value, {"é": ["hello", "world"], "empty": []})
        self.assertTrue(scanned)
        self.assertEqual(set(scanned), {'"'})

    def test_defaults_factories_and_custom_construction_are_not_called(self):
        called = []

        @dataclass
        class Default:
            value: int = 1

        @dataclass
        class Factory:
            value: list[int] = field(default_factory=lambda: called.append("factory") or [])

        @dataclass
        class PostInit:
            value: int

            def __post_init__(self):
                called.append("post_init")

        @dataclass
        class Constructor:
            value: int

            def __init__(self, value):
                called.append("init")
                self.value = value

        for schema in (Default, Factory, PostInit, Constructor):
            with self.subTest(schema=schema.__name__), self.assertRaisesRegex(TypeError, "typed JSON schema:"):
                TWIN.decode('{"value":1}', schema)
        self.assertEqual(called, [])

    def test_twin_invalid_schema_and_text_contract(self):
        for schema in (int | str, dict[int, str], tuple[int, str], "int"):
            with self.subTest(schema=schema), self.assertRaisesRegex(TypeError, "typed JSON schema:"):
                TWIN.decode('null', schema)
        with self.assertRaisesRegex(TypeError, "text must be str"):
            TWIN.decode(b'1', int)


class TypedJsonBenchmarkTests(unittest.TestCase):
    def test_timing_rows_reject_corrupt_evidence(self):
        from bench_typed_json import checked

        expected = "typed_json 10 3 100\n"
        self.assertEqual(checked({"stdout": expected, "stderr": "seconds 0.25\n"}, expected)["consumer_s"], 0.25)
        for error in ("", "seconds nan\n", "seconds inf\n", "seconds 0\n", "seconds -1\n", "seconds 1\nextra\n"):
            with self.subTest(stderr=error), self.assertRaises(ValueError):
                checked({"stdout": expected, "stderr": error}, expected)
        with self.assertRaisesRegex(ValueError, "complete output differs"):
            checked({"stdout": expected + "wrong\n", "stderr": "seconds 0.25\n"}, expected)

    def test_benchmark_record_declarations_are_identical(self):
        import ast

        classes = []
        for variant in ("direct", "generic"):
            body = ast.parse((ROOT / "bench/typed_json" / (variant + ".py")).read_text())
            classes.append([ast.dump(n) for n in body.body if isinstance(n, ast.ClassDef)])
        self.assertEqual(classes[0], classes[1])


if __name__ == "__main__":
    unittest.main()
