"""pystachy check FILE.py --semantic: the errors of independent statements in one run, --json and
--strict; the report's order, its JSON shape and the exit statuses
(docs/compiler-inspection.md#the-check-command).

The default suite runs the hosted compiler and needs no LLVM. PYSTACHY_TEST_COMPILER selects a
native executable.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_stub_listing import STUB

ROOT = Path(__file__).resolve().parents[1]
COMPILER = os.environ.get("PYSTACHY_TEST_COMPILER", "")
REMAIN = "; other errors may remain\n"

# Two functions, each with one error that the other does not depend on
TWO = """\
def a(n: int) -> str:
    return n


def b(s: str) -> int:
    return s


print(a(1), b("x"))
"""

# Module code is compiled first, then the functions: its error at line 16 is the first found, and
# the one that the other commands report. d() has two, in a declaration, which stays one, and in
# a call on the list that another declaration types
ORDER = """\
def a(n: int) -> str:
    return n


def c(n: int) -> None:
    print(n + "x")


def d(n: int) -> None:
    x: int = "a"
    ys: list[int] = []
    ys.append("b")
    print(x, ys)


LIMIT: int = "many"
print(a(1))
c(1)
d(1)
print(len(5))
print(LIMIT)
"""

# Only f()'s call compiles note() for an int, and only that types ITEMS: without the call, g()'s
# read of ITEMS is an error that the program does not have
TEMPLATE = """\
ITEMS = []


def note(x):
    ITEMS.append(x)


def f(n: int) -> None:
    note(n + "a")


def g() -> int:
    return ITEMS[0]


f(1)
print(g())
"""

# The call that fails is the one that types the field: first() has no error of its own
FILL = """\
class Bag:
    def __init__(self) -> None:
        self.items = []

    def add(self, x: int) -> None:
        self.items.append(x + "a")

    def first(self) -> int:
        return self.items[0]


b = Bag()
b.add(1)
print(b.first())
"""

# The call in the statement that fails is what gives the empty list its type, through fill()'s
# parameter: without it, the read after it is an error that the program does not have
USE = """\
def fill(xs: list[int]) -> int:
    xs.append(1)
    return 1


def total() -> int:
    items = []
    print(fill(items) + "a")
    return items[0]


def b(s: str) -> int:
    return s


print(total(), b("x"))
"""

# SEEN takes its type from the get() of the statement that fails: first() has no error of its own
GLOBAL_USE = """\
SEEN = {}


def note(k: str) -> int:
    print(SEEN.get(k, 1) + "a")
    return 1


def first() -> int:
    return SEEN["a"]


print(note("a"), first())
"""

# The value of x's declaration would have narrowed it to str for size(x): the check ends there
NARROWED = """\
def size(s: str) -> int:
    return len(s)


def a(n: int) -> int:
    x: str | None = n + "a"
    return size(x)


def b(s: str) -> int:
    return s


print(a(1), b("x"))
"""

# An annotated float holds an int as it is: range(x) compiles where the value is one
JOINED = """\
def a(n: int) -> int:
    x: float = len(n)
    return len(range(x))


def b(s: str) -> int:
    return s


print(a(1), b("x"))
"""

# half() returns an int | float once its return is one: the check does not go past it
JOINED_RETURN = """\
def half(n: int) -> float:
    return len(n)


def b(s: str) -> int:
    return s


print(half(1), b("x"))
"""

# An annotated int holds a member of an IntEnum class as it is, where the program has one
MEMBERS = """\
from enum import Enum, IntEnum


class Color(BASE):
    RED = 1


def a(s: str) -> int:
    return s


def b(n: int) -> str:
    return n


print(a("x"), b(1), Color.RED)
"""

# Words.items() is compiled for the calls that reach it, and the statement that fails before it
# makes a Words is the only one that does: the error in items() is not found
UNMADE = """\
from typing import Iterator, Protocol


class Source(Protocol):
    def items(self, k: int) -> Iterator[str]: ...


class Words:
    def __init__(self) -> None:
        self.words = ["x", "yy"]

    def items(self, k: int) -> Iterator[str]:
        return iter(self.words[:k] + 1)


def take(s: Source) -> list[str]:
    return list(s.items(2))


print(len(5), take(Words()))
"""

# Only the comparison that the statement in error would have made calls Equal.__eq__()
UNCOMPARED = """\
class Equal:
    def __eq__(self, other: object) -> bool:
        return len(5) == 1


def same(n: int) -> bool:
    e = Equal()
    print(len(n), n == e)
    return True


print(same(1))
"""

# Only a call compiles the code of a function that a variable holds: f's is the statement in error
HELD = """\
def outer() -> int:
    f = lambda: len(5)
    print(str(1) + 1, f())
    return 1


print(outer())
"""

# ... and the code of fib, which the object that lru_cache() makes holds in a field
WRAPPED = """\
from functools import lru_cache


@lru_cache(maxsize=None)
def fib(n: int) -> int:
    return len(5)


print(str(1) + 1, fib(3))
"""

# Nothing calls the lambda, so nothing compiles its code: with a statement left out, the check
# cannot tell that from a function which only that statement called
UNCALLED = """\
def outer() -> int:
    unused = lambda: 1
    print(str(1) + 1)
    print(len(5))
    return 1


print(outer())
"""

# The loop over names is compiled once for each name of the display, which getattr() needs
DISPLAY = """\
class Point:
    def __init__(self) -> None:
        self.x = 1
        self.y = 2


p = Point()
names: list[int] = ["x", "y"]
total = 0
for name in names:
    total += getattr(p, name)
print(total)
"""

# collections.abc.Set[str] is a set[str] until a statement gives one a frozenset: a pass that
# finds one compiles the program again with each a set or a frozenset, and k == frozenset() so
ABSTRACT = """\
from collections.abc import Set


def size(s: Set[str]) -> int:
    return len(s)


def empty() -> Set[str]:
    return set()


print(str(size(frozenset({"c"}))) + 1)
k = empty()
print(k == frozenset())
"""

# One store of a Reg makes every list[dict[str, int]] hold both, and the code that reads them is
# compiled so: without ms.append(Reg(...)), line 59 of
# tests/programs/classes/builtin_subclass_family_inplace_operand.py (d |= src[i]) is an error
FAMILY = """\
class Reg(dict[str, int]):
    pass


ms: list[dict[str, int]] = []
print(len(5), ms.append(Reg({"b": 2})))
src: list[dict[str, int]] = []
src.append(Reg({"c": 3}))
d = ms[0]
d |= src[0]
print(d)
"""

# An assignment that no annotation declares gives x its type: the check ends there
ASSIGN = """\
def a(n: int) -> int:
    x = n + "a"
    return x


def b(s: str) -> int:
    return s


print(a(1), b("x"))
"""

# find() returns str | None, used as a str behind a check where the program runs
NONE_USE = """\
def find(names: list[str], key: str) -> str | None:
    for name in names:
        if name == key:
            return name
    return None


print(find(["a"], "b").upper())
"""

# The same use, after a test: nothing to warn of
NONE_TESTED = """\
def find(names: list[str], key: str) -> str | None:
    for name in names:
        if name == key:
            return name
    return None


found = find(["a"], "a")
if found is not None:
    print(found.upper())
"""

# sign(0) ends without a return
NO_RETURN = """\
def sign(n: int) -> int:
    if n > 0:
        return 1
    elif n < 0:
        return -1


def sign3(n: int) -> int:
    if n > 0:
        return 1
    elif n < 0:
        return -1
    return 0


print(sign(5), sign3(0))
"""


# An operator on a value that may be None, which a local's test narrows and a module variable's
# does not: the compiler guards each use of TOTAL, tested or not, so none of them is listed
ARITHMETIC = """\
def first(xs: list[int]) -> int | None:
    return xs[0] if xs else None


def tested(xs: list[int]) -> int:
    x = first(xs)
    if x is not None:
        return x + 1
    return 0


def untested(xs: list[int]) -> int:
    return first(xs) + 1


TOTAL = first([3])
if TOTAL is not None:
    print(TOTAL + 1)
print(tested([1]), untested([1]))
"""


# find(), kind() and count() cannot end without returning, though the compiler ends each with
# the raise all the same; leaves() can, through its break
ENDLESS = """\
def find(xs: list[int], k: int) -> int:
    i = 0
    while True:
        if xs[i] == k:
            return i
        i += 1


def leaves(xs: list[int], k: int) -> int:
    i = 0
    while True:
        if xs[i] == k:
            break
        i += 1


def kind(n: int) -> str:
    match n:
        case 0:
            return "zero"
        case _:
            return "other"


def count(n: int) -> int:
    while n > 0:
        n -= 1
    else:
        return n


print(find([1, 2], 2), leaves([1], 1), kind(1), count(2))
"""


# The first error found is the module's, at the last line; sign() can end without a return
MIXED = """\
def sign(n: int) -> int:
    if n > 0:
        return 1


def a(n: int) -> str:
    return n


def b(s: str) -> int:
    return s


print(sign(1), a(1), b("x") + "y")
"""

CLEAN = "def twice(n: int) -> int:\n    return 2 * n\n\n\nprint(twice(2))\n"

# abort() and quit() are the program's own, and return: the code after each call in error is
# compiled as after any other call, where x may still be None
OWN_ENDS = """\
class Conn:
    def abort(self, why: str) -> None:
        print(why)


def quit(why: str) -> None:
    print(why)


def g(v: int) -> int:
    return v


def f(c: Conn, x: int | None) -> int:
    if x is None:
        c.abort(1)
    return g(x)


def h(x: int | None) -> int:
    if x is None:
        quit(1)
    return g(x)


print(f(Conn(), 2), h(2))
"""

# Each call in error ends the program, under the names that the imports give sys.exit(): the
# code after it is compiled as after the call, where x is no longer None
REAL_ENDS = """\
import sys
import sys as system
from sys import exit as leave


def g(v: int) -> int:
    return v


def a(x: int | None) -> int:
    if x is None:
        sys.exit(1, 2)
    return g(x)


def b(x: int | None) -> int:
    if x is None:
        system.exit(1, 2)
    return g(x)


def c(x: int | None) -> int:
    if x is None:
        leave(1, 2)
    return g(x)


def d(x: int | None) -> int:
    if x is None:
        exit(1, 2)
    return g(x)


print(a(1), b(1), c(1), d(1))
"""

# describe() is compiled again for an int and total() for a tuple, each by the call in error
# alone: describe(2) does not compile ('int' has no method 'hex')
OWN_INSTANCE = """\
from typing import Sequence


def describe(x: float) -> str:
    return x.hex()


def total(xs: Sequence[int]) -> int:
    ys = xs + [1]
    return len(ys)


print(describe(1.5), total([1, 2]))
print(describe(2, 3))
print(total((1, 2), 5))
"""

# P(1) compiles P.__init__() for an int, which makes the field an int | float: show() compiles
# with it, and without it line 8 is an error ('float' has no method 'bit_length')
OWN_FIELD = """\
class P:
    def __init__(self, x: float) -> None:
        self.x = x


def show(p: P) -> None:
    if isinstance(p.x, int):
        print(p.x.bit_length())
    else:
        print(p.x.hex())


show(P(1, 2))
show(P(2.5))
"""

# The arguments of the calls in error are floats and strs as the statements have them: neither
# call compiles scale() again
PLAIN_ARGS = """\
def scale(x: float, k: float) -> float:
    return x * k


a: float = 3.0
print(scale(a, "2"))
print(scale(a, 2.0) + "x")
"""

# code() takes a member of Color as it is, and P.double() is called through its class
OTHER_INSTANCES = """\
from enum import IntEnum


class Color(IntEnum):
    RED = 1


class P:
    def __init__(self, n: int) -> None:
        self.n = n

    def double(self) -> int:
        return self.n * 2


def code(n: int) -> int:
    return n + 1


print(code(2), P(1).double())
CALL
"""

# Box.__eq__() is compiled again for None, which no call but the one in error compares with:
# so compiled, it does not pass its parameter to size()
NONE_COMPARED = """\
def size(v: list[int]) -> int:
    return len(v)


class Box:
    def __init__(self, xs: list[int]) -> None:
        self.xs = xs

    def __eq__(self, other: list[int]) -> bool:
        return size(other) == len(self.xs)


b = Box([1])
print(b == [1])
print(len(5), b == None)
"""

# The else of the for loop leaves the while loop around it: outer() can end without returning
BROKEN = """\
def outer(xs: list[int]) -> int:
    while True:
        for x in xs:
            if x > 3:
                return x
        else:
            break


print(outer([4]))
"""

# Neither function can end without returning: assert_never() always raises, and the last case
# takes every value
CLOSED = """\
from typing import assert_never


def kind(x: int | str) -> int:
    if isinstance(x, int):
        return 1
    elif isinstance(x, str):
        return 2
    else:
        assert_never(x)


def pick(v: int) -> int:
    match v:
        case 1:
            return 10
        case other:
            return other


print(kind(1), pick(2))
"""

# Each function ends in a call that never returns, under a name that an import statement
# gives it: of the module, of the function, or of a module that the program imports
ENDS_BY_IMPORT = """\
import sys as system
import typing as t
from sys import exit as leave
from typing import assert_never as never

import ends


def a(x: int) -> int:
    if x > 0:
        return 1
    system.exit(2)


def b(x: int) -> int:
    if x > 0:
        return 1
    leave(2)


def c(x: int | str) -> int:
    if isinstance(x, int):
        return 1
    elif isinstance(x, str):
        return 2
    else:
        never(x)


def d(x: int | str) -> int:
    if isinstance(x, int):
        return 1
    elif isinstance(x, str):
        return 2
    else:
        t.assert_never(x)


def e(x: int) -> int:
    import sys
    if x > 0:
        return 1
    sys.exit(2)


print(a(1), b(1), c(1), d(1), e(1), ends.kind(1))
"""

ENDS = """\
from typing import assert_never


def kind(x: int | str) -> int:
    if isinstance(x, int):
        return 1
    elif isinstance(x, str):
        return 2
    else:
        assert_never(x)
"""

# exit() is the function's own, and returns: last() can end without returning
OWN_EXIT = """\
def last(x: int) -> int:
    def exit(n: int) -> None:
        print(n)

    if x > 0:
        return 1
    exit(2)


print(last(1))
"""

# quit() is the program's own, and returns: tail() can end without returning
OWN_QUIT = """\
def quit(why: str) -> None:
    print(why)


def tail(n: int) -> int:
    if n > 0:
        return n
    quit("none")


print(tail(1))
"""

ORDERING = """\
def below(s: int | None) -> bool:
    return s < 3


def after(s: str | None) -> bool:
    return "a" <= s


def tested(s: int | None) -> bool:
    return s is not None and s >= 3


print(below(1), after("b"), tested(4))
"""

# The compiler guards each use, which cannot fail: see() and the generator expression assign
# best and y as functions of their own, so no test narrows them; and k may be None only as
# every object of a class may be, which its annotation does not say
UNTOLD = """\
class V:
    def __init__(self, n: int) -> None:
        self.n = n


def counter(xs: list[int]) -> int:
    best: int | None = None

    def see(v: int) -> None:
        nonlocal best
        if best is None or v > best:
            best = v

    for x in xs:
        see(x)
    if best is not None:
        return best * 2
    return -1


def last(xs: list[int]) -> int:
    y: int | None = None
    for _ in ((y := x) for x in xs):
        pass
    if y is not None:
        return y * 2
    return -1


def power(base: int, k: "V | int") -> int:
    if isinstance(k, V):
        return base ** k.n
    return base ** k


print(counter([1, 2]), last([3]), power(2, 3), power(2, V(2)))
"""

# The compiler narrows a field after a test, not after an assignment: it guards len()
FIELD = """\
class Node:
    def __init__(self) -> None:
        self.label: str | None = None


def size(n: Node) -> int:
    if n.label is None:
        n.label = "x"
    return len(n.label)


print(size(Node()))
"""

# The error is found again in the declaration that stays (x: list = x)
AGAIN = """\
def g() -> list[int]:
    return [1, 2]


x: list = g(1)
y: int = x[0] + 1
print(y)
"""

# An imported module's functions are compiled where they are called
HELPER = """\
def run(x: int) -> int:
    y: str = x
    return x
"""


class CheckDiagnostics(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="pystachy-check-")
        self.addCleanup(temporary.cleanup)
        self.dir = Path(temporary.name)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("PYSTACHY_")}
        self.env["PYSTACHY_CACHE"] = str(self.dir / "cache")

    def pystachy(self, *args):
        command = [COMPILER] if COMPILER else [sys.executable, "-B", str(ROOT / "pystachy.py")]
        return subprocess.run(command + list(args), cwd=self.dir, env=self.env, capture_output=True,
                              text=True, timeout=600)

    def check(self, source, *args, name="p.py"):
        (self.dir / name).write_text(source)
        return self.pystachy("check", name, *args)

    def errors(self, run):
        # the lines of the errors a text report lists, as LINE: MESSAGE, and its other lines
        listed, other = [], []
        for line in run.stderr.splitlines():
            if line.startswith("p.py:") and ": error: " in line:
                listed.append(line[len("p.py:"):].replace(": error: ", ": ", 1))
            else:
                other.append(line)
        return listed, other

    def test_independent_errors_are_all_reported(self):
        run = self.check(TWO, "--semantic")
        self.assertEqual((run.returncode, run.stdout), (1, ""))
        self.assertEqual(run.stderr, "p.py:2: error: expected str, got int\n"
                                     "p.py:6: error: expected int, got str\n")

    def test_the_first_error_is_the_one_other_commands_report(self):
        for source in (TWO, ORDER, TEMPLATE, FILL, USE, GLOBAL_USE, NARROWED, JOINED, JOINED_RETURN, UNMADE, UNCOMPARED, HELD, WRAPPED, UNCALLED, DISPLAY, ABSTRACT,
                       FAMILY,
                       ASSIGN,
                       MIXED):
            with self.subTest(source=source.splitlines()[:3]):
                check = self.check(source, "--semantic")
                ir = self.pystachy("ir", "p.py")
                self.assertEqual((ir.returncode, ir.stdout, len(ir.stderr.splitlines())), (1, "", 1))
                self.assertEqual(check.returncode, 1)
                self.assertTrue(check.stderr.startswith(ir.stderr), check.stderr)

    def test_the_first_error_found_comes_first_and_the_rest_by_line(self):
        run = self.check(ORDER, "--semantic")
        listed, other = self.errors(run)
        self.assertEqual(listed, ["16: expected int, got str",
                                  "2: expected str, got int",
                                  "6: unsupported operand type(s) for +: 'int' and 'str'",
                                  "10: expected int, got str",
                                  "12: expected int, got str: 'ys' holds int items; annotate it with their union (ys: list[int | str] = ...)",
                                  "20: unsupported call len(int)"])
        self.assertEqual((run.returncode, run.stdout, other), (1, "", []))

    def test_warnings_take_their_lines_among_the_errors(self):
        run = self.check(MIXED, "--strict")
        self.assertEqual((run.returncode, run.stdout), (1, ""))
        self.assertEqual([line.split(": ", 2)[:2] for line in run.stderr.splitlines()],
                         [["p.py:14", "error"], ["p.py:1", "warning"], ["p.py:7", "error"], ["p.py:11", "error"]])
        report = json.loads(self.check(MIXED, "--strict", "--json").stdout)
        self.assertEqual([(d["line"], d["severity"]) for d in report["diagnostics"]],
                         [(14, "error"), (1, "warning"), (7, "error"), (11, "error")])
        self.assertEqual(report["complete"], True)

    def test_no_error_is_invented_from_a_statement_left_out(self):
        run = self.check(TEMPLATE, "--semantic")
        listed, other = self.errors(run)
        self.assertEqual(listed, ["9: unsupported operand type(s) for +: 'int' and 'str'"])
        self.assertEqual(len(other), 1, run.stderr)
        self.assertTrue(other[0].startswith("pystachy check: note: stopped at an error at p.py:13, which is not reported: "), other)
        self.assertIn("note()", other[0])
        self.assertTrue(run.stderr.endswith(REMAIN), run.stderr)
        # (the error that only the program without the call has)
        (self.dir / "p.py").write_text(TEMPLATE.replace('    note(n + "a")\n', "    pass\n"))
        self.assertIn("p.py:13: error: ", self.pystachy("ir", "p.py").stderr)

    def test_a_call_that_types_a_container_ends_the_check(self):
        run = self.check(FILL, "--semantic")
        listed, other = self.errors(run)
        self.assertEqual(listed, ["6: unsupported operand type(s) for +: 'int' and 'str'"])
        self.assertEqual(len(other), 1, run.stderr)
        self.assertTrue(other[0].startswith("pystachy check: note: stopped at the last error: its statement calls append() "), other)
        run = self.check(ASSIGN, "--semantic")
        listed, other = self.errors(run)
        self.assertEqual(listed, ["2: unsupported operand type(s) for +: 'int' and 'str'"])
        self.assertTrue(len(other) == 1 and other[0].startswith("pystachy check: note: stopped at the last error: its statement binds names"), other)

    def test_a_statement_that_may_type_an_empty_container_ends_the_check(self):
        run = self.check(USE, "--semantic")
        listed, other = self.errors(run)
        self.assertEqual(listed, ["8: unsupported operand type(s) for +: 'int' and 'str'"])
        self.assertEqual(other, ["pystachy check: note: stopped at the last error: its statement names 'items', a container made empty "
                                 "with no annotation: the statement may decide its type; other errors may remain"])
        # (the error that only the program without the statement has)
        (self.dir / "p.py").write_text(USE.replace('    print(fill(items) + "a")\n', "    pass\n"))
        self.assertIn("p.py:9: error: cannot infer the type of 'items'", self.pystachy("ir", "p.py").stderr)
        run = self.check(GLOBAL_USE, "--semantic")
        listed, other = self.errors(run)
        self.assertEqual(listed, ["5: unsupported operand type(s) for +: 'int' and 'str'"])
        self.assertEqual(other, ["pystachy check: note: stopped at an error at p.py:10, which is not reported: without the statements left out, "
                                 "'SEEN' has another type, or none yet; other errors may remain"])

    def test_a_value_that_decides_more_than_its_annotation_ends_the_check(self):
        why = "whose value may decide more of its type than the annotation does; other errors may remain"
        run = self.check(NARROWED, "--semantic")
        listed, other = self.errors(run)
        self.assertEqual(listed, ["6: unsupported operand type(s) for +: 'int' and 'str'"])
        self.assertEqual(other, ["pystachy check: note: stopped at the last error: its statement declares 'x', " + why])
        run = self.check(JOINED, "--semantic")
        listed, other = self.errors(run)
        self.assertEqual(listed, ["2: unsupported call len(int)"])
        self.assertEqual(other, ["pystachy check: note: stopped at the last error: its statement declares 'x', " + why])
        # (with an int there, the range() after it compiles: its error would be the check's own)
        (self.dir / "p.py").write_text(JOINED.replace("len(n)", "n").replace("return s", "return 1"))
        self.assertEqual(self.pystachy("ir", "p.py").stderr, "")
        (self.dir / "p.py").write_text(JOINED.replace("len(n)", "x").replace("return s", "return 1"))
        self.assertIn("p.py:3: error: expected int, got float", self.pystachy("ir", "p.py").stderr)
        run = self.check(JOINED_RETURN, "--semantic")
        listed, other = self.errors(run)
        self.assertEqual(listed, ["2: unsupported call len(int)"])
        self.assertEqual(other, ["pystachy check: note: stopped at the last error: its statement returns in a function annotated float, "
                                 "where the value returned may decide more of the type than the annotation does; other errors may remain"])

    def test_an_int_is_more_than_an_int_only_where_an_enum_has_int_members(self):
        run = self.check(MEMBERS.replace("BASE", "Enum"), "--semantic")
        listed, other = self.errors(run)
        self.assertEqual(listed, ["9: expected int, got str", "13: expected str, got int"])
        self.assertEqual(other, [])
        run = self.check(MEMBERS.replace("BASE", "IntEnum"), "--semantic")
        listed, other = self.errors(run)
        self.assertEqual(listed, ["9: expected int, got str"])
        self.assertEqual(other, ["pystachy check: note: stopped at the last error: its statement returns in a function annotated int, "
                                 "where the value returned may decide more of the type than the annotation does; other errors may remain"])

    def test_code_that_only_a_statement_left_out_reaches_makes_the_report_incomplete(self):
        run = self.check(UNMADE, "--semantic")
        listed, other = self.errors(run)
        self.assertEqual(listed, ["20: unsupported call len(int)"])
        self.assertEqual(other, ["pystachy check: note: without the statements left out, nothing has compiled Words.items(), "
                                 "which may decide types that other code reads; other errors may remain"])
        report = json.loads(self.check(UNMADE, "--semantic", "--json").stdout)
        self.assertFalse(report["complete"])
        self.assertEqual([d["line"] for d in report["diagnostics"]], [20])
        # (the error that the report does not hold)
        (self.dir / "p.py").write_text(UNMADE.replace("len(5), ", ""))
        self.assertIn("p.py:13: error: ", self.pystachy("ir", "p.py").stderr)
        run = self.check(UNCOMPARED, "--semantic")
        listed, other = self.errors(run)
        self.assertEqual(listed, ["8: unsupported call len(int)"])
        self.assertEqual(other, ["pystachy check: note: without the statements left out, nothing has compiled Equal.__eq__(), "
                                 "which an operator there may call; other errors may remain"])
        (self.dir / "p.py").write_text(UNCOMPARED.replace("len(n), ", ""))
        self.assertIn("p.py:3: error: unsupported call len(int)", self.pystachy("ir", "p.py").stderr)

    def test_a_statement_that_names_a_variable_holding_a_function_ends_the_check(self):
        for source, name, line in ((HELD, "f", 2), (WRAPPED, "fib", 6)):
            with self.subTest(name=name):
                run = self.check(source, "--semantic")
                listed, other = self.errors(run)
                at = source.splitlines().index([text for text in source.splitlines() if "str(1) + 1" in text][0]) + 1
                self.assertEqual(listed, [f'{at}: can only concatenate str (not "int") to str'])
                self.assertEqual(other, [f"pystachy check: note: stopped at the last error: its statement names '{name}', which holds a function "
                                         "that the statement may be alone to compile; other errors may remain"])
                self.assertFalse(json.loads(self.check(source, "--semantic", "--json").stdout)["complete"])
                # (the error that only the statement's call finds)
                (self.dir / "p.py").write_text(source.replace("str(1) + 1, ", ""))
                self.assertIn(f"p.py:{line}: error: unsupported call len(int)", self.pystachy("ir", "p.py").stderr)

    def test_a_function_that_nothing_calls_makes_the_report_incomplete(self):
        run = self.check(UNCALLED, "--semantic")
        listed, other = self.errors(run)
        self.assertEqual(listed, ['3: can only concatenate str (not "int") to str', "4: unsupported call len(int)"])
        self.assertEqual(other, ["pystachy check: note: without the statements left out, nothing has called outer.<locals>.<lambda>(), "
                                 "whose code is compiled where it is called; other errors may remain"])
        report = json.loads(self.check(UNCALLED, "--semantic", "--json").stdout)
        self.assertFalse(report["complete"])
        self.assertEqual([d["line"] for d in report["diagnostics"]], [3, 4])
        # (with the function called, or without it, the same report is complete)
        report = json.loads(self.check(UNCALLED.replace("return 1", "return unused()"), "--semantic", "--json").stdout)
        self.assertEqual(([d["line"] for d in report["diagnostics"]], report["complete"]), ([3, 4], True))
        report = json.loads(self.check(UNCALLED.replace("    unused = lambda: 1\n", ""), "--semantic", "--json").stdout)
        self.assertEqual(([d["line"] for d in report["diagnostics"]], report["complete"]), ([2, 3], True))

    def test_a_declaration_with_a_display_ends_the_check(self):
        run = self.check(DISPLAY, "--semantic")
        listed, other = self.errors(run)
        self.assertEqual(listed, ["8: expected int, got str"])
        self.assertEqual(other, ["pystachy check: note: stopped at the last error: its statement declares 'names' with a display, "
                                 "which other code may be compiled from; other errors may remain"])
        # (the loop compiles with the display, and not with a value that is none)
        (self.dir / "p.py").write_text(DISPLAY.replace("list[int]", "list[str]"))
        self.assertEqual(self.pystachy("ir", "p.py").stderr, "")
        (self.dir / "p.py").write_text(DISPLAY.replace("names: list[int] = [\"x\", \"y\"]", "names: list[str] = sorted([\"x\", \"y\"])"))
        self.assertIn("p.py:11: error: getattr() of a name only the run time knows", self.pystachy("ir", "p.py").stderr)

    def test_what_a_pass_decided_for_a_statement_left_out_keeps_later_errors_back(self):
        run = self.check(ABSTRACT, "--semantic")
        listed, other = self.errors(run)
        self.assertEqual(listed, ['12: can only concatenate str (not "int") to str'])
        self.assertEqual(other, ["pystachy check: note: stopped at an error at p.py:14, which is not reported: without the statements left out, "
                                 "the compiler's passes decide 'join abstract-sets' another way, or not yet; other errors may remain"])
        # (the error kept back is not the program's: line 14 compiles once line 12 does, and fails without it)
        fixed = ABSTRACT.replace("str(size(frozenset({\"c\"}))) + 1", "size(frozenset({\"c\"}))")
        self.assertNotEqual(fixed, ABSTRACT)
        (self.dir / "p.py").write_text(fixed)
        self.assertEqual(self.pystachy("ir", "p.py").stderr, "")
        (self.dir / "p.py").write_text(ABSTRACT.replace("print(str(size(frozenset({\"c\"}))) + 1)", "pass"))
        self.assertIn("p.py:14: error: cannot infer the type of an empty frozenset", self.pystachy("ir", "p.py").stderr)
        # (a statement in error before it gives a Set its frozenset: no pass has decided yet)
        run = self.check(ABSTRACT.replace("str(size(frozenset({\"c\"}))) + 1", "len(5), size(frozenset({\"c\"}))"), "--semantic")
        listed, other = self.errors(run)
        self.assertEqual(listed, ["12: unsupported call len(int)"])
        self.assertEqual(other, ["pystachy check: note: stopped at the last error: the program annotates collections.abc.Set, which is a set until "
                                 "a statement gives one a frozenset, and this one may; other errors may remain"])

    def test_a_class_that_derives_from_a_container_type_ends_the_check(self):
        run = self.check(FAMILY, "--semantic")
        listed, other = self.errors(run)
        self.assertEqual(listed, ["6: unsupported call len(int)"])
        self.assertEqual(other, ["pystachy check: note: stopped at the last error: a class of the program derives from list or dict, "
                                 "and what the containers of that type hold may depend on any statement; other errors may remain"])
        (self.dir / "p.py").write_text(FAMILY.replace("len(5), ", ""))
        self.assertEqual(self.pystachy("ir", "p.py").stderr, "")

    def test_a_declaration_of_builtin_types_is_left_without_its_value(self):
        run = self.check(JOINED.replace("x: float", "x: int").replace("len(range(x))", "x"), "--semantic")
        listed, other = self.errors(run)
        self.assertEqual(listed, ["2: unsupported call len(int)", "7: expected int, got str"])
        self.assertEqual(other, [])

    def test_max_errors_stops_and_says_so(self):
        run = self.check(ORDER, "--semantic", "--max-errors", "2")
        listed, other = self.errors(run)
        self.assertEqual(listed, ["16: expected int, got str", "20: unsupported call len(int)"])
        self.assertEqual(other, ["pystachy check: note: stopped at 2 errors (--max-errors); other errors may remain"])
        self.assertEqual(run.returncode, 1)
        before = self.pystachy("check", "--max-errors", "2", "--semantic", "p.py")
        self.assertEqual((before.returncode, before.stderr), (1, run.stderr))
        # (as many errors as the limit: the check has not compiled the program without the last)
        self.assertEqual(self.check(TWO, "--semantic", "--max-errors", "2").stderr.splitlines()[2:], other)
        joined = self.check(ORDER, "--semantic", "--max-errors=2")
        self.assertEqual((joined.returncode, joined.stderr), (1, run.stderr))
        before = self.pystachy("check", "--max-errors=2", "--semantic", "p.py")
        self.assertEqual((before.returncode, before.stderr), (1, run.stderr))
        # (a digit that is no ASCII digit, and a number past six digits, are no numbers here)
        for bad in (["--max-errors"], ["--max-errors", "0"], ["--max-errors", "many"], ["--max-errors", "\u00b2"], ["--max-errors", "1234567"],
                    ["--max-errors="], ["--max-errors=0"], ["--max-errors=-1"]):
            with self.subTest(bad=bad):
                run = self.check(TWO, "--semantic", *bad)
                self.assertEqual((run.returncode, run.stdout), (2, ""))
                self.assertEqual(run.stderr, "pystachy check: error: --max-errors takes a number from 1 to 999999\n")

    def test_max_errors_changes_nothing_in_a_parse(self):
        # (without --semantic, --strict or --stubs the check only parses, and ends at its first error)
        for options in (["--max-errors", "1"], ["--max-errors=1"]):
            with self.subTest(options=options):
                run = self.check(TWO, *options)
                self.assertEqual((run.returncode, run.stdout, run.stderr), (0, "", ""))
        run = self.check(TWO, "--max-errors", "none")
        self.assertEqual((run.returncode, run.stdout), (2, ""))

    def test_json_holds_the_same_report(self):
        run = self.check(ORDER, "--semantic", "--json")
        self.assertEqual((run.returncode, run.stderr), (1, ""))
        report = json.loads(run.stdout)
        self.assertEqual(sorted(report), ["complete", "diagnostics", "version"])
        self.assertEqual((report["version"], report["complete"]), (1, True))
        self.assertEqual([(d["file"], d["line"], d["severity"]) for d in report["diagnostics"]],
                         [("p.py", n, "error") for n in (16, 2, 6, 10, 12, 20)])
        self.assertEqual(report["diagnostics"][1]["message"], "expected str, got int")
        self.assertEqual({key for d in report["diagnostics"] for key in d}, {"file", "line", "severity", "message"})
        text, _ = self.errors(self.check(ORDER, "--semantic"))
        self.assertEqual([f"{d['line']}: {d['message']}" for d in report["diagnostics"]], text)

    def test_json_has_one_shape(self):
        # {"version": 1, "complete": bool, "stopped": str (only when not complete),
        #  "diagnostics": [{"file": str, "line": int, "severity": "error" | "warning" | "note", "message": str}]}
        seen = set()
        for source, options, complete in ((CLEAN, ["--semantic"], True), (TWO, ["--semantic"], True), (FILL, ["--semantic"], False),
                                          (MIXED, ["--strict"], True), (STUB, ["--stubs"], True), ("x = (1\n", [], False)):
            with self.subTest(options=options, source=source.splitlines()[:2]):
                run = self.check(source, "--json", *options)
                self.assertEqual(run.stderr, "")
                self.assertEqual(run.stdout.count("\n"), 1)
                report = json.loads(run.stdout)
                self.assertEqual(list(report), ["version", "complete", "diagnostics"] if complete else ["version", "complete", "stopped", "diagnostics"])
                self.assertIs(type(report["version"]), int)
                self.assertEqual(report["version"], 1)
                self.assertIs(report["complete"], complete)
                if not complete:
                    self.assertIs(type(report["stopped"]), str)
                    self.assertNotEqual(report["stopped"], "")
                for d in report["diagnostics"]:
                    self.assertEqual(list(d), ["file", "line", "severity", "message"])
                    self.assertEqual([type(d[key]) for key in d], [str, int, str, str])
                    self.assertGreaterEqual(d["line"], 1)
                    seen.add(d["severity"])
        self.assertEqual(seen, {"error", "warning", "note"})

    def test_exit_statuses(self):
        # 0: nothing reported (notes are no findings); 1: an error, or a warning of --strict; 2: a wrong command line
        for source, options, status in ((CLEAN, [], 0), (CLEAN, ["--semantic"], 0), (CLEAN, ["--strict"], 0), (CLEAN, ["--json"], 0),
                                        (CLEAN, ["--strict", "--json"], 0), (STUB, ["--stubs"], 0), (STUB, ["--stubs", "--json"], 0),
                                        (NO_RETURN, ["--semantic"], 0), (NO_RETURN, ["--strict"], 1), (NO_RETURN, ["--strict", "--json"], 1),
                                        (TWO, [], 0), (TWO, ["--semantic"], 1), (TWO, ["--semantic", "--json"], 1), (TWO, ["--strict"], 1),
                                        (FILL, ["--semantic"], 1), ("x = (1\n", [], 1), ("x = (1\n", ["--json"], 1),
                                        (CLEAN, ["--semantic", "--max-errors", "none"], 2), (CLEAN, ["--json", "--max-errors", "0"], 2)):
            with self.subTest(options=options, source=source.splitlines()[:2]):
                self.assertEqual(self.check(source, *options).returncode, status)

    def test_json_says_when_the_check_is_incomplete(self):
        run = self.check(ORDER, "--json", "--semantic", "--max-errors", "1")
        report = json.loads(run.stdout)
        self.assertEqual((run.returncode, run.stderr, report["complete"]), (1, "", False))
        self.assertEqual(report["stopped"], "stopped at 1 error (--max-errors)")
        self.assertEqual(len(report["diagnostics"]), 1)
        report = json.loads(self.check(TEMPLATE, "--semantic", "--json").stdout)
        self.assertEqual((report["complete"], [d["line"] for d in report["diagnostics"]]), (False, [9]))
        self.assertIn("p.py:13", report["stopped"])

    def test_json_of_a_program_without_errors_and_of_a_parse(self):
        run = self.check("print(1)\n", "--semantic", "--json")
        self.assertEqual((run.returncode, run.stderr), (0, ""))
        self.assertEqual(json.loads(run.stdout), {"version": 1, "complete": True, "diagnostics": []})
        run = self.check("print(1)\n", "--json")
        self.assertEqual((run.returncode, json.loads(run.stdout)), (0, {"version": 1, "complete": True, "diagnostics": []}))
        # (without --semantic only the parse: a type error is none, a syntax error is one)
        self.assertEqual(json.loads(self.check(TWO, "--json").stdout)["diagnostics"], [])
        run = self.check("x = (1\n", "--json")
        report = json.loads(run.stdout)
        plain = self.check("x = (1\n")
        self.assertEqual((run.returncode, run.stderr, report["complete"], plain.returncode), (1, "", False, 1))
        self.assertEqual(len(report["diagnostics"]), 1)
        d = report["diagnostics"][0]
        self.assertEqual(f"{d['file']}:{d['line']}: {d['severity']}: {d['message']}\n", plain.stderr)

    def test_json_escapes_what_a_message_and_a_file_name_hold(self):
        name = 'q"b\\c.py'
        run = self.check('def f() -> int:\n    return "a\\tb\\"c"\n\n\nprint(f() + "\\\\")\n', "--semantic", "--json", name=name)
        report = json.loads(run.stdout)
        self.assertEqual({d["file"] for d in report["diagnostics"]}, {name})
        self.assertEqual([d["line"] for d in report["diagnostics"]], [5, 2])
        text = self.pystachy("check", name, "--semantic").stderr.splitlines()
        self.assertEqual([f"{d['file']}:{d['line']}: error: {d['message']}" for d in report["diagnostics"]], text)

    def test_strict_warns_where_the_compiled_program_keeps_the_failure(self):
        for source, warning in ((NONE_USE, "p.py:8: warning: a value that may be None is used here: at run time, None raises "
                                           "AttributeError: 'NoneType' object has no attribute 'upper'; test it with 'is not None' first\n"),
                                (NO_RETURN, "p.py:1: warning: sign() can end without returning a value, which its annotation does not "
                                            "allow: at run time, that raises RuntimeError; end it with a return or a raise\n")):
            with self.subTest(warning=warning):
                plain = self.check(source, "--semantic")
                self.assertEqual((plain.returncode, plain.stdout, plain.stderr), (0, "", ""))
                run = self.check(source, "--strict")
                self.assertEqual((run.returncode, run.stdout, run.stderr), (1, "", warning))
                both = self.check(source, "--semantic", "--strict")
                self.assertEqual((both.returncode, both.stderr), (1, warning))
                report = json.loads(self.check(source, "--strict", "--json").stdout)
                self.assertEqual(report["complete"], True)
                self.assertEqual([f"{d['file']}:{d['line']}: {d['severity']}: {d['message']}\n" for d in report["diagnostics"]], [warning])

    def test_strict_is_silent_for_tested_values_and_complete_functions(self):
        for source in (NONE_TESTED, CLEAN):
            with self.subTest(source=source.splitlines()[0]):
                run = self.check(source, "--strict")
                self.assertEqual((run.returncode, run.stdout, run.stderr), (0, "", ""))

    def test_strict_lists_an_operator_on_none_and_no_use_of_a_module_variable(self):
        run = self.check(ARITHMETIC, "--strict")
        self.assertEqual((run.returncode, run.stdout), (1, ""))
        self.assertEqual(run.stderr, "p.py:13: warning: a value that may be None is used here: at run time, None raises TypeError: "
                                     "unsupported operand type(s) for +: 'NoneType' and 'int'; test it with 'is not None' first\n")

    def test_strict_does_not_list_a_function_whose_shape_cannot_reach_its_end(self):
        run = self.check(ENDLESS, "--strict")
        self.assertEqual((run.returncode, run.stdout), (1, ""))
        self.assertEqual(len(run.stderr.splitlines()), 1, run.stderr)
        self.assertTrue(run.stderr.startswith("p.py:9: warning: leaves() can end without returning a value"), run.stderr)

    def test_strict_reports_errors_first_and_warnings_of_the_rest(self):
        run = self.check(TWO + NONE_USE, "--strict")
        self.assertEqual(run.returncode, 1)
        self.assertEqual(run.stderr.splitlines()[:2], ["p.py:2: error: expected str, got int", "p.py:6: error: expected int, got str"])
        self.assertEqual(len(run.stderr.splitlines()), 3, run.stderr)
        self.assertTrue(run.stderr.splitlines()[2].startswith("p.py:17: warning: a value that may be None is used here"), run.stderr)

    def test_a_function_of_the_program_named_as_one_that_ends_it_ends_nothing(self):
        run = self.check(OWN_ENDS, "--semantic")
        listed, other = self.errors(run)
        self.assertEqual(listed, ["16: expected str, got int",
                                  "17: argument 1 of g() may be None (int | None); test it with 'is not None' first",
                                  "22: expected str, got int",
                                  "23: argument 1 of g() may be None (int | None); test it with 'is not None' first"])
        self.assertEqual(other, [])
        # (the errors after the calls are the program's: it has them once the calls compile)
        (self.dir / "p.py").write_text(OWN_ENDS.replace("abort(1)", 'abort("1")').replace("quit(1)", 'quit("1")'))
        self.assertTrue(self.pystachy("ir", "p.py").stderr.startswith("p.py:17: error: argument 1 of g() may be None"))
        # (--strict: the use after the call is of a value that may be None)
        run = self.check(OWN_ENDS.replace("g(x)", "x + 1"), "--strict")
        self.assertEqual([line.split(": ", 2)[:2] for line in run.stderr.splitlines()],
                         [["p.py:16", "error"], ["p.py:17", "warning"], ["p.py:22", "error"], ["p.py:23", "warning"]])

    def test_a_call_that_ends_the_program_ends_its_block_under_any_name(self):
        run = self.check(REAL_ENDS, "--semantic")
        listed, other = self.errors(run)
        self.assertEqual(listed, [f"{line}: sys.exit() takes at most 1 argument (2 given)" for line in (12, 18, 24, 30)])
        self.assertEqual(other, [])

    def test_a_call_that_may_compile_its_own_instance_ends_the_check(self):
        why = "pystachy check: note: stopped at the last error: its statement calls {}, which is compiled again for each call that gives {}, as this one may; other errors may remain"
        run = self.check(OWN_INSTANCE, "--semantic")
        listed, other = self.errors(run)
        self.assertEqual(listed, ["14: describe() takes 1 positional argument but 2 were given"])
        self.assertEqual(other, [why.format("describe()", "a parameter annotated float an int")])
        self.assertEqual(json.loads(self.check(OWN_INSTANCE, "--semantic", "--json").stdout)["complete"], False)
        # (what a complete report would have missed: the call compiles describe() for an int)
        (self.dir / "p.py").write_text(OWN_INSTANCE.replace("describe(2, 3)", "describe(2)").replace("(1, 2), 5", "[1, 2]"))
        self.assertTrue(self.pystachy("ir", "p.py").stderr.startswith("p.py:5: error: 'int' has no method 'hex'"))
        run = self.check(OWN_INSTANCE.replace("print(describe(2, 3))\n", ""), "--semantic")
        listed, other = self.errors(run)
        self.assertEqual(listed, ["14: total() takes 1 positional argument but 2 were given"])
        self.assertEqual(other, [why.format("total()", "a parameter annotated Sequence a tuple")])
        run = self.check(OWN_FIELD, "--semantic")
        listed, other = self.errors(run)
        self.assertEqual(listed, ["13: P.__init__() takes 2 positional arguments but 3 were given"])
        self.assertEqual(other, [why.format("P.__init__()", "a parameter annotated float an int")])
        # (the error at line 8 that only the program without the call has)
        (self.dir / "p.py").write_text(OWN_FIELD.replace("P(1, 2)", "P(1)"))
        self.assertEqual(self.pystachy("check", "p.py", "--semantic").returncode, 0)
        (self.dir / "p.py").write_text(OWN_FIELD.replace("show(P(1, 2))\n", ""))
        self.assertTrue(self.pystachy("ir", "p.py").stderr.startswith("p.py:8: error: 'float' has no method 'bit_length'"))

    def test_other_calls_that_compile_an_instance_end_the_check(self):
        for call, text in (('print(code(Color.RED, "x"))', "its statement calls code(), which is compiled again for each call that gives a parameter annotated int or str an enum's member, as this one may"),
                           ('print(P.double(P(1), 2))', "its statement calls P.double() through its class, for which it is compiled again")):
            with self.subTest(call=call):
                run = self.check(OTHER_INSTANCES.replace("CALL", call + "\nprint(len(5))"), "--semantic")
                listed, other = self.errors(run)
                self.assertEqual(len(listed), 1, run.stderr)
                self.assertTrue(listed[0].startswith("21: "), listed)
                self.assertEqual(other, [f"pystachy check: note: stopped at the last error: {text}; other errors may remain"])

    def test_a_comparison_that_may_compile_a_method_for_none_ends_the_check(self):
        run = self.check(NONE_COMPARED, "--semantic")
        listed, other = self.errors(run)
        self.assertEqual(listed, ["15: unsupported call len(int)"])
        self.assertEqual(other, ["pystachy check: note: stopped at the last error: its statement may compare a value with None, "
                                 "for which Box.__eq__() is compiled again; other errors may remain"])
        (self.dir / "p.py").write_text(NONE_COMPARED.replace("len(5), ", ""))
        self.assertTrue(self.pystachy("ir", "p.py").stderr.startswith("p.py:10: error: argument 1 of size() may be None"))

    def test_arguments_of_the_annotated_types_compile_no_instance(self):
        run = self.check(PLAIN_ARGS, "--semantic")
        listed, other = self.errors(run)
        self.assertEqual(listed, ["6: expected float, got str", "7: unsupported operand type(s) for +: 'float' and 'str'"])
        self.assertEqual(other, [])

    def test_json_reports_a_program_that_cannot_be_read(self):
        (self.dir / "d.py").mkdir()
        for name, why in (("nosuch.py", "file not found"), ("d.py", "is a directory, not a file")):
            for options in (["--json"], ["--semantic", "--json"], ["--strict", "--json", "--max-errors", "3"]):
                with self.subTest(name=name, options=options):
                    run = self.pystachy("check", name, *options)
                    self.assertEqual((run.returncode, run.stderr), (1, ""))
                    self.assertEqual(json.loads(run.stdout), {"version": 1, "complete": False, "stopped": "stopped before the program was read",
                                                              "diagnostics": [{"file": name, "line": 0, "severity": "error", "message": why}]})
            for options in ([], ["--semantic"]):
                with self.subTest(name=name, options=options):
                    run = self.pystachy("check", name, *options)
                    self.assertEqual((run.returncode, run.stdout, run.stderr), (1, "", f"{name}:0: error: {why}\n"))

    @unittest.skipIf(os.geteuid() == 0, "the administrator reads every file")
    def test_json_reports_a_file_without_read_permission(self):
        (self.dir / "p.py").write_text(TWO)
        (self.dir / "p.py").chmod(0)
        run = self.pystachy("check", "p.py", "--semantic", "--json")
        self.assertEqual((run.returncode, run.stderr), (1, ""))
        self.assertEqual(json.loads(run.stdout)["diagnostics"], [{"file": "p.py", "line": 0, "severity": "error", "message": "cannot be read"}])
        run = self.pystachy("check", "p.py")
        self.assertEqual((run.returncode, run.stdout, run.stderr), (1, "", "p.py:0: error: cannot be read\n"))

    def test_json_reports_a_wrong_setting(self):
        self.env["PYSTACHY_OPT_IN"] = "bogus"
        why = "PYSTACHY_OPT_IN: 'bogus' is not dynamic-any, python-int or lib (comma-separated)"
        run = self.check(TWO, "--semantic", "--json")
        self.assertEqual((run.returncode, run.stderr), (1, ""))
        self.assertEqual(json.loads(run.stdout)["diagnostics"], [{"file": "p.py", "line": 0, "severity": "error", "message": why}])
        run = self.check(TWO, "--semantic")
        self.assertEqual((run.returncode, run.stdout, run.stderr), (1, "", f"p.py:0: error: {why}\n"))

    def test_json_of_a_file_name_that_is_no_utf8_is_utf8(self):
        name = os.fsdecode(b"bad\xff\xc3\xa9.py")
        (self.dir / name).write_text(TWO)
        command = [COMPILER] if COMPILER else [sys.executable, "-B", str(ROOT / "pystachy.py")]
        run = subprocess.run(command + ["check", name, "--semantic", "--json"], cwd=self.dir, env=self.env, capture_output=True, timeout=600)
        self.assertEqual(run.returncode, 1)
        report = json.loads(run.stdout.decode("utf-8"))
        # (the byte that is no UTF-8 is the lone surrogate that Python reads it as: PEP 383)
        self.assertEqual([os.fsencode(d["file"]) for d in report["diagnostics"]], [os.fsencode(name)] * 2)
        self.assertIn(b"bad\\udcff\\u00e9.py", run.stdout)

    def test_strict_sees_a_break_in_the_else_of_an_inner_loop(self):
        run = self.check(BROKEN, "--strict")
        self.assertEqual((run.returncode, run.stdout), (1, ""))
        self.assertEqual(run.stderr, "p.py:1: warning: outer() can end without returning a value, which its annotation does not "
                                     "allow: at run time, that raises RuntimeError; end it with a return or a raise\n")

    def test_strict_does_not_list_a_function_that_assert_never_or_a_capture_closes(self):
        run = self.check(CLOSED, "--strict")
        self.assertEqual((run.returncode, run.stdout, run.stderr), (0, "", ""))

    def test_strict_lists_a_function_that_ends_in_the_programs_own_quit(self):
        run = self.check(OWN_QUIT, "--strict")
        self.assertEqual((run.returncode, run.stdout), (1, ""))
        self.assertTrue(run.stderr.startswith("p.py:5: warning: tail() can end without returning a value"), run.stderr)
        self.assertEqual(len(run.stderr.splitlines()), 1, run.stderr)
        run = self.check(OWN_EXIT, "--strict")
        self.assertEqual((run.returncode, run.stdout), (1, ""))
        self.assertTrue(run.stderr.startswith("p.py:1: warning: last() can end without returning a value"), run.stderr)
        self.assertEqual(len(run.stderr.splitlines()), 1, run.stderr)

    def test_strict_knows_a_call_that_never_returns_by_the_name_an_import_gives_it(self):
        (self.dir / "ends.py").write_text(ENDS)
        run = self.check(ENDS_BY_IMPORT, "--strict")
        self.assertEqual((run.returncode, run.stdout, run.stderr), (0, "", ""))

    def test_a_call_that_ends_the_program_under_a_functions_own_import_ends_its_block(self):
        source = REAL_ENDS.replace("def a(x: int | None) -> int:\n", "def a(x: int | None) -> int:\n    import sys\n")
        run = self.check(source, "--semantic")
        listed, other = self.errors(run)
        self.assertEqual(listed, [f"{line}: sys.exit() takes at most 1 argument (2 given)" for line in (13, 19, 25, 31)])
        self.assertEqual(other, [])

    def test_strict_lists_an_ordering_of_a_value_that_may_be_none(self):
        run = self.check(ORDERING, "--strict")
        self.assertEqual((run.returncode, run.stdout), (1, ""))
        warning = "p.py:{}: warning: a value that may be None is used here: at run time, None raises TypeError: {}; test it with 'is not None' first\n"
        self.assertEqual(run.stderr, warning.format(2, "'<' not supported between instances of 'NoneType' and 'int'")
                         + warning.format(6, "'<=' not supported between instances of 'str' and 'NoneType'"))

    def test_strict_lists_no_use_that_the_annotation_or_a_test_rules_out(self):
        run = self.check(UNTOLD, "--strict")
        self.assertEqual((run.returncode, run.stdout, run.stderr), (0, "", ""))
        # (the same union with None in its annotation: the use after isinstance() may be of None)
        run = self.check(UNTOLD.replace('"V | int"', "V | int | None"), "--strict")
        self.assertEqual((run.returncode, len(run.stderr.splitlines())), (1, 1), run.stderr)
        self.assertTrue(run.stderr.startswith("p.py:33: warning: a value that may be None is used here"), run.stderr)

    def test_strict_follows_the_compilers_narrowing_of_a_field(self):
        run = self.check(FIELD, "--strict")
        self.assertEqual((run.returncode, run.stdout), (1, ""))
        self.assertEqual(run.stderr, "p.py:9: warning: a value that may be None is used here: at run time, None raises TypeError: "
                                     "object of type 'NoneType' has no len(); test it with 'is not None' first\n")

    def test_the_note_names_a_reported_error_as_reported(self):
        run = self.check(AGAIN, "--semantic")
        self.assertEqual(run.stderr, "p.py:5: error: unsupported type annotation\n"
                                     "pystachy check: note: stopped at the last error: it is found again without its statement" + REMAIN)

    def test_the_note_names_an_imported_function_as_messages_do(self):
        (self.dir / "h2.py").write_text(HELPER)
        run = self.check("import h2 as hh\nprint(hh.run(1, 2))\n", "--semantic")
        self.assertEqual(run.stderr, "p.py:2: error: run() takes 1 positional argument but 2 were given\n"
                                     "pystachy check: note: without the statements left out, nothing has compiled h2.run(), "
                                     "which may decide types that other code reads" + REMAIN)

    def test_a_warning_of_the_compilers_own_is_no_part_of_the_report(self):
        # (a misplaced '# pystachy:' comment: a line on standard error, as for the other commands)
        source = "x: int = 1\n# pystachy: dynamic-any\nprint(x)\n"
        run = self.check(source, "--semantic", "--json")
        self.assertEqual((run.returncode, json.loads(run.stdout)), (0, {"version": 1, "complete": True, "diagnostics": []}))
        self.assertTrue(run.stderr.startswith("p.py:2: warning: '# pystachy: dynamic-any' has no effect here"), run.stderr)
        self.assertEqual(len(run.stderr.splitlines()), 1)
        (self.dir / "p.py").write_text(source)
        self.assertEqual(self.pystachy("ir", "p.py").stderr, run.stderr)

    def test_every_statement_left_out_is_found_again_in_each_compilation(self):
        # (errors of a module's code and of one function, more than the default limit)
        source = "def f() -> None:\n" + "".join(f'    a{i}: int = "a"\n' for i in range(4)) + "\n\n"
        source += "".join(f'v{i}: int = "a"\n' for i in range(24)) + "f()\n"
        run = self.check(source, "--semantic", "--max-errors", "40", "--json")
        report = json.loads(run.stdout)
        self.assertEqual((run.returncode, report["complete"]), (1, True))
        self.assertEqual(sorted(d["line"] for d in report["diagnostics"]), list(range(2, 6)) + list(range(8, 32)))

    def test_other_commands_report_one_error_as_before(self):
        (self.dir / "p.py").write_text(TWO)
        run = self.pystachy("ir", "p.py")
        self.assertEqual((run.returncode, run.stdout, run.stderr), (1, "", "p.py:2: error: expected str, got int\n"))
        (self.dir / "p.py").write_text(NONE_USE)
        run = self.pystachy("check", "p.py")
        self.assertEqual((run.returncode, run.stdout, run.stderr), (0, "", ""))


if __name__ == "__main__":
    unittest.main()
