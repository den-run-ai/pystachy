"""A chain of attribute reads spells its dotted name with one call per attribute."""
from functools import partial
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.pystachy_compiler import driver, loader
from src.pystachy_compiler.program import gen_path_of
from src.pystachy_compiler.syntax import Node


def chain(attributes):
    # the expression b.a0.a1...: a name and that many attribute reads of it
    n = Node("name", "b", 1)
    for i in range(attributes):
        n = Node("attr", f"a{i}", 1, [n])
    return n


def program(depth):
    # chains of 2 * depth attributes: at module level, as a call's receiver and in a function
    reads = ".v.w" * depth
    return ("class B:\n    def __init__(self) -> None:\n        self.v = self\n        self.w = self\n\n"
            "    def me(self) -> \"B\":\n        return self\n\n\n"
            f"b = B()\nx = b{reads}\nprint(x is b, b{reads}.me() is b)\n\n\n"
            f"def f(c: B) -> B:\n    return c{reads}\n\n\nprint(f(b) is b)\n")


class Spelling:
    # what gen_path_of reads of a compiler: its own path_of, counted (failing past limit calls,
    # where spelling each base twice would not finish)
    def __init__(self, limit):
        self.calls = 0
        self.limit = limit

    def path_of(self, n):
        self.calls += 1
        if self.calls > self.limit:
            raise AssertionError(f"path_of called more than {self.limit} times")
        return gen_path_of(self, n)


class AttributeChainTests(unittest.TestCase):
    def counted_dotted(self, run, limit):
        # run() with loader.dotted counting its calls (its own included): the count (failing past
        # limit calls, where spelling each base twice would not finish)
        calls = 0
        dotted = loader.dotted

        def count(n):
            nonlocal calls
            calls += 1
            if calls > limit:
                raise AssertionError(f"dotted called more than {limit} times")
            return dotted(n)

        with patch.object(loader, "dotted", count):
            run()
        return calls

    def test_dotted_calls_itself_once_per_attribute(self):
        spelled = "b." + ".".join(f"a{i}" for i in range(40))
        self.assertEqual(self.counted_dotted(lambda: self.assertEqual(loader.dotted(chain(40)), spelled), 1000), 41)
        # not a dotted name: an attribute of a call
        self.assertEqual(loader.dotted(Node("attr", "x", 1, [Node("call", "", 1, [chain(3)])])), "")

    def test_path_of_calls_itself_once_per_attribute(self):
        spelling = Spelling(1000)
        self.assertEqual(spelling.path_of(chain(40)), "b." + ".".join(f"a{i}" for i in range(40)))
        self.assertEqual(spelling.calls, 41)
        self.assertEqual(Spelling(1000).path_of(Node("attr", "x", 1, [Node("call", "", 1, [chain(3)])])), "")

    def test_compile_calls_grow_polynomially(self):
        counts = [self.counted_dotted(partial(driver.compile_program, "chain.py", program(depth), [], ""), 10 ** 6)
                  for depth in (4, 8)]
        # twice the attributes: at most 8 times the calls (a walk spells each prefix of a chain
        # again), where spelling each base twice made about 250 times as many
        self.assertLessEqual(counts[1], 8 * counts[0], counts)


if __name__ == "__main__":
    unittest.main()
