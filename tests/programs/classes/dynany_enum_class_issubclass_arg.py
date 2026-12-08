# pystachy: dynamic-any
# issubclass() with an enum class held as an Any value as its second argument: a class that
# does not derive from it answers False, as CPython's does, not TypeError (#1940)
from enum import Enum
from typing import Any


class Color(Enum):
    RED = 1


class P:
    pass


def main() -> None:
    ks: list[Any] = [Color, P, int, object]
    ts: list[Any] = [int, P, Color, type(Color.RED), object]
    for t in ts:
        row: list[str] = []
        for k in ks:
            try:
                row.append(str(issubclass(t, k)))
            except TypeError as e:
                row.append(f"TypeError {e}")
        print(row)
    k: Any = Color
    c: Any = Color
    print(issubclass(P, (k, P)), issubclass(int, (k, P)), issubclass(c, (P, k)))
    print(issubclass(int, k), issubclass(bool, k), issubclass(c, k))


main()
