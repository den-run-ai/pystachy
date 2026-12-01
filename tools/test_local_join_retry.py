"""Retry only a function whose own unannotated locals widen, without changing emitted programs.

Each case compiles the same source twice: once with Gen.local_again disabled (the
whole-program Rejoin pass that every join took before) and once as the compiler does.
The emitted LLVM must be identical; the counts show which work the retry skipped.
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
                    # The negative control: the same compiler with only the local retry removed.
                    stack.enter_context(patch.object(Gen, "local_again", return_value=False))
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
        return ir, len(passes), bodies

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

    def assert_program_retry(self, source):
        without, with_retry = self.pair(source)
        self.assertEqual((without[1], with_retry[1]), (2, 2))
        self.assertEqual(without[0], with_retry[0])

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

    def test_global_join_keeps_program_retry(self):
        self.assert_program_retry("""
            total = 0
            def add(x: float) -> None:
                global total
                total += x
            add(1.5)
            print(total)
        """)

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

    def test_return_that_a_recursive_call_read_keeps_program_retry(self):
        self.assert_program_retry("""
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

    def test_dynamic_program_new_dispatcher_keeps_program_retry(self):
        # The discarded body asks for a dispatcher of an Any value's attribute, whose work later
        # code compiles: the retry must not inherit it (replay_state counts the registries).
        self.assert_program_retry("""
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

    def test_field_and_other_pending_joins_keep_program_retry(self):
        programs = ["""
            class Box:
                def __init__(self) -> None:
                    self.v = 0
            b = Box()
            b.v = 2.5
            print(b.v)
        """, """
            def target(xs: list[float]) -> float:
                total = 0
                for x in xs:
                    total += x
                return total / len(xs)
            count = 0
            count = count + 0.5
            print(target([1.5]), count)
        """]
        for source in programs:
            with self.subTest(source=source):
                self.assert_program_retry(source)

    def test_captured_local_keeps_program_retry(self):
        self.assert_program_retry("""
            def outer(xs: list[float]) -> None:
                total = 0
                def get():
                    return total
                for x in xs:
                    total += x
                print(get())
            outer([1.5, 2.5])
        """)

    def test_nested_function_and_lambda_keep_program_retry(self):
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
                self.assert_program_retry(source)

    def test_generator_keeps_program_retry(self):
        self.assert_program_retry("""
            def running(xs: list[float]):
                total = 0
                for x in xs:
                    total += x
                    yield total
            print(list(running([1.5, 2.5])))
        """)

    def test_new_dependency_keeps_program_retry(self):
        # The discarded body specializes show() for an int, which the retry must not inherit.
        self.assert_program_retry("""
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
    # (a read of Gen.hints that bypasses the log could hide the first read of a join, which the
    # restart tool reports, and which compiling a body again in place would rely on: #1804)
    ALLOWED = {
        "driver.py": None,  # (the driver passes the facts' hints in and learns them)
        "unions.py": {"gen_hint", "gen_hint_has", "gen_hint_scan", "gen_local_hint", "gen_local_again"},
        "gen.py": {"__init__"},
    }

    def test_every_hint_read_goes_through_the_log(self):
        import ast
        found = []
        for path in sorted((ROOT / "src/pystachy_compiler").glob("*.py")):
            allowed = self.ALLOWED.get(path.name, set())
            if allowed is None:
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for fn in ast.walk(tree):
                if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                for node in ast.walk(fn):
                    if isinstance(node, ast.Attribute) and node.attr == "hints" and fn.name not in allowed:
                        found.append(f"{path.name}:{node.lineno} in {fn.name}")
        self.assertEqual(sorted(set(found)), [])


if __name__ == "__main__":
    unittest.main()
