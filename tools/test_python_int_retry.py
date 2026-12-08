"""Bound promoting-int inference to its function without changing emitted programs."""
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


class PythonIntRetryTests(unittest.TestCase):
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
                    # A negative control: run the same compiler with a body's in-place retry (joins_again) removed.
                    stack.enter_context(patch.object(Gen, "joins_again", return_value=[]))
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

    def pair(self, source, modules=None, retry_error=False):
        source = textwrap.dedent(source).lstrip()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "main.py"
            path.write_text(source, encoding="utf-8")
            for name, code in (modules or {}).items():
                (path.parent / name).write_text(textwrap.dedent(code).lstrip(), encoding="utf-8")
            without = self.compile(path, source, False)
            with_retry = self.compile(path, source, True, retry_error)
        return without, with_retry

    def test_local_accumulator_retries_only_its_function(self):
        without, with_retry = self.pair("""
            # pystachy: python-int
            def untouched(n: int) -> int:
                return n

            def target(n: int) -> int:
                total = 0
                for i in range(n):
                    total += i
                return total
            print(untouched(3), target(4))
        """)
        self.assertEqual((without[1], with_retry[1]), (2, 1))
        self.assertEqual((without[2]["untouched"], with_retry[2]["untouched"]), (2, 1))
        self.assertEqual(with_retry[2]["target"], 2)
        self.assertEqual(without[0], with_retry[0])

    def test_multiple_locals_share_one_retry(self):
        without, with_retry = self.pair("""
            # pystachy: python-int
            def target(n: int) -> int:
                a = 0
                b = 0
                for i in range(n):
                    b += a
                    a += i
                return a + b
            print(target(4))
        """)
        self.assertEqual((without[1], with_retry[1]), (2, 1))
        self.assertEqual(with_retry[2]["target"], 2)
        self.assertEqual(without[0], with_retry[0])

    def test_callable_result_widens_an_unopted_module_local(self):
        without, with_retry = self.pair("""
            # pystachy: python-int
            from fixed import target
            print(target())
        """, {"fixed.py": """
            from typing import Callable
            def value() -> int:
                return 1
            f: Callable[[], int] = value
            def target():
                total = 0
                for i in range(3):
                    total += f()
                return total
        """})
        self.assertEqual((without[1], with_retry[1]), (2, 1))
        self.assertEqual((without[2]["value"], with_retry[2]["value"]), (2, 1))
        self.assertEqual(with_retry[2]["target"], 2)
        self.assertEqual(without[0], with_retry[0])

    def test_generic_result_widens_an_unopted_module_local(self):
        without, with_retry = self.pair("""
            # pystachy: python-int
            from fixed import target
            print(target())
        """, {"fixed.py": """
            from typing import Generic, TypeVar
            T = TypeVar('T')
            class Box(Generic[T]):
                def __init__(self, value: T) -> None:
                    self.value = value
                def get(self) -> T:
                    return self.value
            box = Box(1)
            first = box.get()
            def target():
                total = 0
                for i in range(3):
                    total += box.get()
                return total
        """})
        self.assertEqual((without[1], with_retry[1]), (2, 1))
        self.assertEqual((without[2]["get"], with_retry[2]["get"]), (2, 1))
        self.assertEqual(with_retry[2]["target"], 2)
        self.assertEqual(without[0], with_retry[0])

    def test_first_attempt_dependency_replays_in_place(self):
        without, with_retry = self.pair("""
            # pystachy: python-int
            def echo(x):
                return x
            def target(n: int) -> int:
                total = 0
                for i in range(n):
                    echo(total)
                    total += i
                return total
            print(target(3))
        """)
        # (the body's compile again makes echo's specialization again: tried_back took it back)
        self.assertEqual((without[1], with_retry[1]), (2, 1))
        self.assertEqual(without[0], with_retry[0])

    def test_retry_dependency_replays_with_its_hint(self):
        without, with_retry = self.pair("""
            # pystachy: python-int
            def echo(x):
                return x
            print(echo(0))
            def target(n: int) -> int:
                total = 0
                for i in range(n):
                    echo(total)
                    total += i
                return total
            print(target(3))
        """)
        # echo(int) already exists on the first attempt; target's compile again makes echo(BIG)
        # as the program's next pass would
        self.assertEqual((without[1], with_retry[1]), (2, 1))
        self.assertEqual((without[2]["target"], with_retry[2]["target"]), (2, 2))
        self.assertEqual(without[0], with_retry[0])

    def test_retry_error_keeps_the_hint_for_whole_program_fallback(self):
        without, with_retry = self.pair("""
            # pystachy: python-int
            def target(n: int) -> int:
                total = 0
                for i in range(n):
                    total += i
                return total
            print(target(3))
        """, retry_error=True)
        # Fault injection exercises the normal diagnostic path while the replacement
        # body is provisional. Dropping its hint too early turns this into a rejection.
        self.assertEqual((without[1], with_retry[1]), (2, 2))
        self.assertEqual((without[2]["target"], with_retry[2]["target"]), (2, 3))
        self.assertEqual(without[0], with_retry[0])

    def test_literal_set_root_replays_in_place(self):
        without, with_retry = self.pair("""
            # pystachy: python-int
            def target(n: int) -> int:
                total = 0
                for i in range(n):
                    total += i
                items = {1, 2, 3}
                return total + len(items)
            print(target(3))
        """)
        # This three-item literal creates a cached frozenset and its GC root, which the body's
        # back-out takes back with the rest of what it made (tried_back)
        self.assertEqual((without[1], with_retry[1]), (2, 1))
        self.assertEqual(without[0], with_retry[0])

    def test_indirect_capture_replays_in_place(self):
        without, with_retry = self.pair("""
            # pystachy: python-int
            def target(n: int) -> int:
                total = 0
                initial = total
                def read():
                    return initial
                for i in range(n):
                    total += i
                return total + read()
            print(target(3))
        """)
        self.assertEqual((without[1], with_retry[1]), (2, 1))
        self.assertEqual(without[0], with_retry[0])

    def test_generator_storage_replays_in_place(self):
        without, with_retry = self.pair("""
            # pystachy: python-int
            from typing import Iterator
            def target(n: int) -> Iterator[int]:
                total = 0
                for i in range(n):
                    total += i
                    yield total
            print(list(target(3)))
        """)
        self.assertEqual((without[1], with_retry[1]), (2, 1))
        self.assertEqual(without[0], with_retry[0])

    def test_global_storage_takes_the_programs_next_pass(self):
        # (the module's code, not a body, made the global's first read: the program's next pass, a
        # round from mark A, compiles with the join)
        without, with_retry = self.pair("""
            # pystachy: python-int
            total = 0
            for i in range(3):
                total += i
            print(total)
        """)
        self.assertEqual((without[1], with_retry[1]), (2, 2))
        self.assertEqual(without[0], with_retry[0])

    def test_recursive_inferred_result_replays_in_place(self):
        without, with_retry = self.pair("""
            # pystachy: python-int
            def target(n: int):
                if n == 0:
                    return 0
                total = 0
                total += target(n - 1) + n
                return total
            print(target(3))
        """)
        # (its result's join and then its local's, each first read in target's own compile)
        self.assertEqual((without[1], with_retry[1]), (3, 1))
        self.assertEqual(without[0], with_retry[0])

    def test_captured_and_annotated_storage_stays_unchanged(self):
        programs = ["""
            # pystachy: python-int
            def target(n: int) -> int:
                total = 0
                def read():
                    return total
                for i in range(n):
                    total += i
                return read()
            print(target(3))
        """, """
            # pystachy: python-int
            def target(n: int) -> int:
                total: int = 0
                for i in range(n):
                    total += i
                return total
            print(target(3))
        """]
        for source in programs:
            with self.subTest(source=source):
                without, with_retry = self.pair(source)
                self.assertEqual((without[1], with_retry[1]), (1, 1))
                self.assertEqual(without, with_retry)

    def test_default_integer_policy_does_not_retry_or_change_ir(self):
        without, with_retry = self.pair("""
            def target(n: int) -> int:
                total = 0
                for i in range(n):
                    total += i
                return total
            print(target(3))
        """)
        self.assertEqual((without[1], with_retry[1]), (1, 1))
        self.assertEqual(without, with_retry)


if __name__ == "__main__":
    unittest.main()
