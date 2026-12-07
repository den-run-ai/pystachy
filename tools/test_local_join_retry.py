"""Compile a function again with the joins it found, without changing emitted programs.

Each case compiles the same source twice: once with Gen.joins_again disabled (the
whole-program Rejoin pass that every join took before) and once as the compiler does. The
emitted LLVM must be identical; the counts show which work the retry skipped. joins_again
compiles a body again, from where its compile started, when the body made the first read of
every join it found (#1804).
"""
from collections import Counter
from contextlib import ExitStack
from pathlib import Path
import sys
import tempfile
import textwrap
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.pystachy_compiler import driver  # noqa: E402
from src.pystachy_compiler.gen import Gen  # noqa: E402


class LocalJoinRetryTests(unittest.TestCase):
    def compile(self, path, source, enabled, retry_error=False):
        passes = []  # (whole-program inference passes: a restart is another)
        bodies = Counter()
        program = Gen.program
        body = Gen.function_body
        saved = {name: getattr(driver, name).copy()
                 for name in ("LAMBDAS", "RENAMED", "LIBS", "LINKDL")}

        def observed_program(generator, modules):
            passes.append(generator)
            return program(generator, modules)

        def observed_body(generator, function, statements):
            name = function.name.rsplit("$", 1)[-1]
            bodies[name] += 1
            result = body(generator, function, statements)
            if retry_error and name == "target" and bodies[name] == 2:
                generator.err("injected error in the discarded retry")
            return result

        try:
            with ExitStack() as stack:
                stack.enter_context(patch.object(Gen, "program", observed_program))
                stack.enter_context(patch.object(Gen, "function_body", observed_body))
                if not enabled:
                    # The negative control: the same compiler with the in-place retries removed
                    # (a body's, joins_again, and discover's code's, discover_again).
                    stack.enter_context(patch.object(Gen, "joins_again", return_value=[]))
                    stack.enter_context(patch.object(Gen, "discover_again", return_value=False))
                ir = driver.compile_program(str(path), source,
                                            [str(path.parent), str(ROOT / "lib")], "")
        finally:
            for name, value in saved.items():
                current = getattr(driver, name)
                if isinstance(current, list):
                    current[:] = value
                else:
                    current.clear()
                    current.update(value)
        return ir, len(passes), bodies, sum(generator.rounds for generator in passes)

    def pair(self, source, retry_error=False):
        source = textwrap.dedent(source).lstrip()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "main.py"
            path.write_text(source, encoding="utf-8")
            without = self.compile(path, source, False)
            with_retry = self.compile(path, source, True, retry_error)
        return without, with_retry

    def assert_function_retry(self, source):
        # One whole-program pass instead of two; target's body compiled twice either way.
        without, with_retry = self.pair(source)
        self.assertEqual((without[1], with_retry[1]), (2, 1))
        self.assertEqual(with_retry[2]["target"], 2)
        self.assertEqual(without[0], with_retry[0])
        return without, with_retry

    def assert_replayed(self, source):
        # One whole-program pass instead of two: a body that made the first read of each join it
        # found is compiled again in place (joins_again); identical IR
        without, with_retry = self.pair(source)
        self.assertEqual(without[0], with_retry[0])
        self.assertEqual((without[1], with_retry[1]), (2, 1))
        return without, with_retry

    def assert_program_retry(self, source):
        without, with_retry = self.pair(source)
        self.assertEqual(without[0], with_retry[0])
        self.assertEqual((without[1], with_retry[1]), (2, 2))

    def test_float_accumulator_retries_only_its_function(self):
        without, with_retry = self.assert_function_retry("""
            def untouched(n: int) -> int:
                return n + 1

            def target(xs: list[float]) -> float:
                total = 0
                for x in xs:
                    total += x
                return total / len(xs)
            print(untouched(3), target([1.5, 2.5]))
        """)
        self.assertEqual((without[2]["untouched"], with_retry[2]["untouched"]), (2, 1))

    def test_several_locals_share_one_retry(self):
        self.assert_function_retry("""
            def target(n: int) -> str:
                a = 0
                c = 0
                label = None
                for i in range(n):
                    a += 0.5
                    c = c + i * 0.25
                    label = "x" * i
                return f"{a} {c} {label}"
            print(target(3))
        """)

    def test_method_local_retries_only_its_method(self):
        self.assert_function_retry("""
            class Stats:
                def __init__(self, xs: list[float]) -> None:
                    self.xs = xs

                def target(self) -> float:
                    total = 0
                    for x in self.xs:
                        total += x
                    return total / len(self.xs)
            print(Stats([1.5, 2.5]).target())
        """)

    def test_runtime_declarations_keep_the_whole_program_order(self):
        # The discarded body divides an int total before the retry boxes the union: without
        # rewinding the declarations it made, the retry would reorder the module's declares.
        self.assert_function_retry("""
            def target(xs: list[float]) -> float:
                total = 0
                for x in xs:
                    total += x
                return total / 2

            def boxed(v: int | float) -> int | float:
                return v
            print(target([1.0, 2.0]), boxed(3))
        """)

    def test_recursive_functions_retry_only_their_function(self):
        # Native recursion accounting (docs/internals.md#native-recursion-depth) checks the depth
        # where a recursive body is entered: the retried body gets the same check, whether target
        # calls itself or a function that calls it.
        programs = ["""
            def target(n: int) -> float:
                total = 0
                for i in range(n):
                    total += 0.5
                if n > 0:
                    return total + target(n - 1)
                return total / 1
            print(target(3))
        """, """
            def other(n: int) -> float:
                if n > 0:
                    return target(n - 1) + 1.0
                return 0.0

            def target(n: int) -> float:
                total = 0
                for i in range(n):
                    total += 0.5
                return total + other(n)
            print(target(3))
        """]
        for source in programs:
            with self.subTest(source=source):
                without, with_retry = self.assert_function_retry(source)
                self.assertIn("@pys.recursion.check(", with_retry[0])

    def test_retry_error_keeps_the_hint_for_whole_program_fallback(self):
        without, with_retry = self.pair("""
            def target(xs: list[float]) -> float:
                total = 0
                for x in xs:
                    total += x
                return total / len(xs)
            print(target([1.5]))
        """, retry_error=True)
        # An error while the replacement body is provisional takes the ordinary Rejoin path.
        self.assertEqual((without[1], with_retry[1]), (2, 2))
        self.assertEqual((without[2]["target"], with_retry[2]["target"]), (2, 3))
        self.assertEqual(without[0], with_retry[0])

    def test_global_join_compiles_the_code_again(self):
        # (the module's code made the global's first read, before add widened it: discover's code
        # is compiled again with the join, in the same pass: discover_again)
        without, with_retry = self.assert_replayed("""
            total = 0
            def add(x: float) -> None:
                global total
                total += x
            add(1.5)
            print(total)
        """)
        self.assertEqual((without[3], with_retry[3]), (0, 1))

    def test_specialized_field_join_compiles_the_code_again(self):
        # (Holder(int)'s fields are declared where the module's code makes that specialization, and
        # read there, before a store widens value: discover's code is compiled again with the join)
        without, with_retry = self.assert_replayed("""
            from typing import Any
            class Holder:
                def __init__(self, value: Any) -> None:
                    self.value = value
            h = Holder(1)
            print(h.value)
            h.value = "changed"
            print(repr(h.value))
        """)
        self.assertEqual((without[3], with_retry[3]), (0, 1))

    def test_field_join_read_while_declaring_keeps_program_retry(self):
        # (a field's type is read where its class's fields are declared, before any code: that is
        # not compiled again in place, and the program's next pass compiles with the join)
        without, with_retry = self.pair("""
            class Box:
                def __init__(self) -> None:
                    self.v = 0
            b = Box()
            b.v = 1.5
            print(b.v)
        """)
        self.assertEqual(without[0], with_retry[0])
        self.assertEqual((without[1], with_retry[1], with_retry[3]), (2, 2, 0))

    def test_own_return_join_retries_only_its_function(self):
        # (its caller has not read the result: it is compiled again with the joined return)
        self.assert_function_retry("""
            def target(n: int):
                if n % 2 == 0:
                    return n // 2
                return n / 2
            print(target(3), target(4))
        """)

    def test_none_local_retries_only_its_function(self):
        # (a local first assigned None, read before a later loop store types it: T | None)
        self.assert_function_retry("""
            def target(n: int) -> None:
                y = None
                for i in range(n):
                    print("truthy" if y else "falsy")
                    w = i * 10 + 5
                    y = w
                print(y is None)
            target(3)
        """)

    def test_return_that_a_recursive_call_read_replays_in_place(self):
        self.assert_replayed("""
            def target(n: int):
                if n <= 0:
                    return 0
                if n % 2 == 0:
                    return target(n - 1) + 1
                return n / 2
            print(target(3), target(4))
        """)

    def test_dynamic_program_local_join_retries_only_its_function(self):
        self.assert_function_retry("""
            # pystachy: dynamic-any
            from typing import Any

            def target(xs: list[float]) -> float:
                total = 0
                for x in xs:
                    total += x
                return total / len(xs)

            box: Any = target([1.5, 2.5])
            print(box)
        """)

    def test_dynamic_program_new_dispatcher_replays_in_place(self):
        # The discarded body asks for a dispatcher of an Any value's attribute, whose work later
        # code compiles: the retry must not inherit it (tried_back takes back the registries).
        self.assert_replayed("""
            # pystachy: dynamic-any
            from typing import Any

            class P:
                def __init__(self) -> None:
                    self.w = 2

            def target(o: Any, xs: list[float]) -> float:
                total = 0
                print(o.w)
                for x in xs:
                    total += x
                return total / len(xs)

            print(target(P(), [1.5]))
        """)

    def test_field_join_keeps_program_retry(self):
        # (a field's type is read where its class is declared, before any body: no body holds it)
        self.assert_program_retry("""
            class Box:
                def __init__(self) -> None:
                    self.v = 0
            b = Box()
            b.v = 2.5
            print(b.v)
        """)

    def test_local_and_module_variable_joins_replay_in_place(self):
        # (count's join is found and first read in the module's code, which is compiled again with
        # it before target is compiled, whose own join is then compiled again in place: joins_again)
        self.assert_replayed("""
            def target(xs: list[float]) -> float:
                total = 0
                for x in xs:
                    total += x
                return total / len(xs)
            count = 0
            count = count + 0.5
            print(target([1.5]), count)
        """)

    def test_captured_local_replays_in_place(self):
        self.assert_replayed("""
            def outer(xs: list[float]) -> None:
                total = 0
                def get():
                    return total
                for x in xs:
                    total += x
                print(get())
            outer([1.5, 2.5])
        """)

    def test_nested_function_and_lambda_replay_in_place(self):
        programs = ["""
            def outer(xs: list[float]) -> float:
                def target(ys: list[float]) -> float:
                    total = 0
                    for y in ys:
                        total += y
                    return total / len(ys)
                return target(xs)
            print(outer([1.5, 2.5]))
        """, """
            def target(xs: list[float]) -> str:
                total = 0
                f = lambda v: v * 2
                for x in xs:
                    total += f(x)
                return str(total)
            print(target([1.5]))
        """]
        for source in programs:
            with self.subTest(source=source):
                self.assert_replayed(source)

    def test_generator_replays_in_place(self):
        self.assert_replayed("""
            def running(xs: list[float]):
                total = 0
                for x in xs:
                    total += x
                    yield total
            print(list(running([1.5, 2.5])))
        """)

    def test_new_dependency_replays_in_place(self):
        # The discarded body specializes show() for an int, which the retry must not inherit.
        self.assert_replayed("""
            def show(v):
                return str(v)

            def target(xs: list[float]) -> str:
                total = 0
                out = show(total)
                for x in xs:
                    total += x
                return out + show(total)
            print(target([1.5]))
        """)

    def test_records_the_discarded_body_made_are_made_again(self):
        # The discarded body makes the reflection record of P's class name, and stores to o.v after
        # a test narrowed it: the retry makes the record again where it asks for it, and reads the
        # narrowed o.v before its own store, with no stamp of the discarded store (path_live).
        self.assert_replayed("""
            class P:
                def __init__(self) -> None:
                    self.v: int | None = 1

            def target(o: P, xs: list[float]) -> str:
                total = 0
                name = type(o).__name__
                got = 0
                if o.v is not None:
                    got = o.v + 1
                o.v = 2
                for x in xs:
                    total += x
                return name + str(total) + str(got)
            print(target(P(), [1.5]))
        """)

    def test_program_without_joins_is_unchanged(self):
        without, with_retry = self.pair("""
            def target(xs: list[float]) -> float:
                total = 0.0
                for x in xs:
                    total += x
                return total
            print(target([1.5]))
        """)
        self.assertEqual((without[1], with_retry[1]), (1, 1))
        self.assertEqual(without, with_retry)


class HintReadsTests(unittest.TestCase):
    # (a read of Gen.hints that bypasses the log could hide the first read of a join, and a body
    # compiled again with it would not be what the next pass compiles: joins_again)
    ALLOWED = {
        "driver.py": None,  # (the driver passes the facts' hints in and learns them)
        "unions.py": {"gen_hint", "gen_hint_has", "gen_hint_scan", "gen_local_hint"},
        "dynamic.py": {"gen_joins_again", "gen_joins_settled", "gen_discover_again"},
        "gen.py": {"__init__"},
    }

    def test_every_hint_read_goes_through_the_log(self):
        import ast
        found = []
        for path in sorted((ROOT / "src/pystachy_compiler").glob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            allowed = self.ALLOWED.get(path.name, set())
            if allowed is None:
                continue
            for fn in ast.walk(tree):
                if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                for node in ast.walk(fn):
                    if isinstance(node, ast.Attribute) and node.attr == "hints" and fn.name not in allowed:
                        found.append(f"{path.name}:{node.lineno} in {fn.name}")
        # (nested functions are walked with their enclosing one too: report each place once)
        self.assertEqual(sorted(set(found)), [])


if __name__ == "__main__":
    unittest.main()
