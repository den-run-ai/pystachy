# pystachy: dynamic-any
# == and != of a typed dict, whose layout no Any value holds (a dict[str, int], a dict[str, C] of
# a class's objects), and an Any value, in either order (#1996): a dict held as an Any value is
# compared item by item, each in its own layout, as CPython's dict_equal compares them; a value
# that is no dict, a builtin one or an object whose class has no comparison method of the
# program's own, compares as CPython compares it with a dict. So does a typed dict with a
# dict[Any, Any], and a mapping proxy of a dict[str, C] with a dict. Each part is a function, so
# that the module's own code stays within the Lean corpus check's bound on a function's size
from collections import Counter, OrderedDict, defaultdict
from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import Any, NamedTuple


class Color(Enum):
    RED = 1
    BLUE = 2


class Val:
    def __init__(self, v: int) -> None:
        self.v = v

    def __eq__(self, other: object) -> bool:
        print("Val.__eq__", type(other).__name__)
        return isinstance(other, Val) and self.v == other.v


class Plain:
    pass


@dataclass
class Rec:
    x: int


class Pt(NamedTuple):
    x: int


n: dict[str, int] = {"a": 1, "b": 2}
c: dict[str, Color] = {"r": Color.RED}
v: dict[str, Val] = {"k": Val(1)}
t: dict[tuple[str, int], int] = {("a", 1): 1}
k: dict[int, str] = {1: "one"}


def both(label: str, o: Any) -> None:
    print(label, n == o, o == n, n != o, o != n)


# dicts held as Any values
def held() -> None:
    same: Any = {"b": 2, "a": 1}
    other: Any = {"a": 1, "b": 3}
    short: Any = {"a": 1}
    print("n", n == same, same == n, n != same, same != n, n == other, other == n, n != other, n == short)
    red: Any = {"r": Color.RED}
    blue: Any = {"r": Color.BLUE}
    print("c", c == red, red == c, c != blue, blue != c)
    one: Any = {"k": Val(1)}
    two: Any = {"k": Val(2)}
    print("v", v == one)
    print("v-r", one == v)
    print("v-ne", v != two)
    print("v-same", v == {"k": v["k"]})
    tk: Any = {("a", 1): 1}
    print("t", t == tk, tk == t, t != tk)
    bk: Any = {True: "one"}
    print("k", k == bk, bk == k)
    empty: dict[str, int] = {}
    nothing: Any = {}
    print("empty", empty == nothing, nothing == empty, n == nothing)
    # a dict[Any, Any]
    typed: dict[Any, Any] = {"r": Color.RED}
    print("typed", c == typed, typed == c, c != typed)


# values that are no dict
def not_dicts() -> None:
    for x in [None, 2, 2.5, "ab", [("a", 1), ("b", 2)], ("a", "b"), {"a", "b"}, frozenset({"a"})]:
        print(type(x).__name__, n == x, x == n, n != x, x != n)


# lib's mappings
def mappings() -> None:
    both("od", OrderedDict([("a", 1), ("b", 2)]))
    both("od-ne", OrderedDict([("a", 1)]))
    both("counter", Counter({"a": 1, "b": 2}))
    dd: defaultdict[str, int] = defaultdict(int)
    dd["a"] = 1
    dd["b"] = 2
    both("defaultdict", dd)
    both("proxy", MappingProxyType({"a": 1, "b": 2}))


# objects of classes with no comparison method of the program's own
def objects() -> None:
    both("plain", Plain())
    both("rec", Rec(1))
    both("member", Color.RED)
    both("pt", Pt(1))


# a mapping proxy of a dict[str, C]
def proxy() -> None:
    p: Any = MappingProxyType(c)
    print("p", p == {"r": Color.RED}, {"r": Color.RED} == p, p != {"r": Color.BLUE})


held()
not_dicts()
mappings()
objects()
proxy()
