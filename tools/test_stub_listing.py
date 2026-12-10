"""pystachy check FILE.py --stubs: where the compiled program raises a NotImplementedError that the
compiler made in place of an operation it could not compile, and nothing else."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
NOTE = "note: raises NotImplementedError where it runs: "

# A call through Any of a str's bound encode, whose bytes result no Any value can hold, is compiled to
# raise NotImplementedError (tests/deviations/dynany_bound_encode_call.py); area()'s raise is the
# program's own, as CPython's is
STUB = """\
# pystachy: dynamic-any
from typing import Any


def area() -> float:
    raise NotImplementedError("subclasses define area")


def main() -> None:
    x: Any = "ab"
    f: Any = getattr(x, "encode", None)
    try:
        print(f())
    except NotImplementedError as e:
        print("NotImplementedError", e)
    try:
        area()
    except NotImplementedError as e:
        print(e)


main()
"""
ENCODE = "calling str.encode through an Any value is not supported: its bytes result cannot become an Any value"

# | of a typed dict and an object held as Any is a check of the operand's class, whose failure raises
# (tests/deviations/dynany_typed_dict_or_object.py): listed at the check's line, not where the
# function's raise block for it is placed
GUARD = """\
# pystachy: dynamic-any
from typing import Any


class Pair:
    def __ror__(self, other: Any) -> str:
        return "Pair.__ror__ " + str(other)


def merge(d: dict[str, int], x: Any) -> None:
    try:
        print(d | x)
    except NotImplementedError as e:
        print("NotImplementedError", e)
    print("done")


merge({"a": 1}, Pair())
"""

# Outside a try statement the function's raise block for the check is placed at its end, line 9 here,
# and raises there: still listed at the check's line only
GUARD_END = """\
# pystachy: dynamic-any
from typing import Any


def merge(d: dict[str, int], x: Any) -> int:
    print(d | x)
    print("after")
    n = len(d)
    return n


class Pair:
    def __ror__(self, other: Any) -> str:
        return "Pair.__ror__ " + str(other)


print(merge({"a": 1}, Pair()))
"""

TYPED = """\
def area(n: int) -> int:
    if n < 0:
        raise NotImplementedError("negative")
    return n * 2


print(area(4))
"""


class StubListingTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("PYSTACHY_")}

    def check(self, source, *args):
        path = self.dir / "stub_probe.py"
        path.write_text(source)
        run = subprocess.run([sys.executable, str(ROOT / "pystachy.py"), "check", str(path), *args],
                             cwd=self.dir, env=self.env, capture_output=True, text=True, timeout=300)
        self.assertEqual((run.returncode, run.stderr), (0, ""))
        return run.stdout.splitlines()

    def own(self, lines):
        # the program's file's (an opt-in library module the program imports lists its own)
        prefix = str(self.dir / "stub_probe.py") + ":"
        return [line[len(prefix):] for line in lines if line.startswith(prefix)]

    def test_compiler_made_raise_is_listed_and_the_programs_own_is_not(self):
        lines = self.own(self.check(STUB, "--stubs"))
        self.assertIn(f"13: {NOTE}{ENCODE}", lines)
        self.assertFalse([line for line in lines if line.startswith("6:")], lines)
        self.assertEqual(lines, sorted(lines, key=lambda line: int(line.split(":")[0])))
        self.assertEqual(len(lines), len(set(lines)))

    def test_a_check_is_listed_at_its_line(self):
        lines = self.own(self.check(GUARD, "--stubs"))
        self.assertTrue(lines and all(line.startswith(f"12: {NOTE}| of a dict[str,int] and an object held as an Any value")
                                      for line in lines), lines)

    def test_a_check_outside_try_is_not_listed_where_its_function_ends(self):
        lines = self.own(self.check(GUARD_END, "--stubs"))
        self.assertTrue(lines and all(line.startswith(f"6: {NOTE}| of a dict[str,int] and an object held as an Any value")
                                      for line in lines), lines)

    def test_typed_program_lists_nothing_and_other_checks_print_nothing(self):
        self.assertEqual(self.check(TYPED, "--stubs"), [])
        self.assertEqual(self.check(STUB, "--semantic"), [])
        self.assertEqual(self.check(STUB), [])

    def test_option_before_the_file(self):
        path = self.dir / "stub_probe.py"
        path.write_text(STUB)
        run = subprocess.run([sys.executable, str(ROOT / "pystachy.py"), "check", "--stubs", str(path)],
                             cwd=self.dir, env=self.env, capture_output=True, text=True, timeout=300)
        self.assertEqual((run.returncode, run.stderr), (0, ""))
        self.assertEqual(run.stdout.splitlines(), self.check(STUB, "--stubs"))


if __name__ == "__main__":
    unittest.main()
