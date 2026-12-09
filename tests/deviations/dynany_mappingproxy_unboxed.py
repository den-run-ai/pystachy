# pystachy: dynamic-any
# Documented deviation (docs/language/compatibility.md#dynamic-any-opt-in-prototype): a mapping
# proxy held as an Any value, of a dict whose items no Any value can hold (a dict[str, list[str]]
# shares its lists with typed code; an IntEnum member is also an int in CPython), raises
# NotImplementedError where its | with an Any value, or an operation whose result holds such an
# item, runs. CPython gives the result. Every other | of Any values compiles and runs (#1945).
# A lib method that returns an item the dict holds (m["a"], m.get("a")), and a program class's
# method of the shape of lib's keys() and copy(), keep raising as other unboxable results do.
# CPython prints the merged dict, [['x']], [('a', ['x'])], {'a': ['x']}, 1, [('ONE', ...)],
# ['x'] twice, ['a'] and {'a': 1}.
from enum import IntEnum
from types import MappingProxyType
from typing import Any


class Num(IntEnum):
    ONE = 1


class Shelf:
    def __init__(self) -> None:
        self.d: dict[str, int] = {"a": 1}

    def keys(self) -> list[str]:
        return list(self.d.keys())

    def copy(self) -> dict[str, int]:
        return self.d.copy()


def attempt(label: str, f: Any) -> None:
    try:
        print(label, f())
    except NotImplementedError as e:
        print(label, "NotImplementedError", e)


d: dict[str, list[str]] = {"a": ["x"]}
m: Any = MappingProxyType(d)
N: Any = Num
s: Any = {1, 2}
x: Any = {"k": 1}
print(sorted(s | {3}), x | {"j": 2}, list(m.keys()), len(m), "a" in m)
attempt("or", lambda: m | {"j": 2})
attempt("ror", lambda: {"j": 2} | m)
attempt("values", lambda: list(m.values()))
attempt("items", lambda: list(m.items()))
attempt("copy", lambda: m.copy())
attempt("member", lambda: N.__members__["ONE"])
attempt("members", lambda: list(N.__members__.items()))
attempt("item", lambda: m["a"])
attempt("get", lambda: m.get("a"))
sh: Any = Shelf()
attempt("shelf keys", lambda: sh.keys())
attempt("shelf copy", lambda: sh.copy())
print(MappingProxyType(d) | {"j": ["y"]}, list(Num.__members__.items()), Shelf().keys(), Shelf().copy())
