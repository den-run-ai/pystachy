# pystachy: dynamic-any
# A set or frozenset held in Any: dir() lists its type's names as typed code's dir() does, vars()
# and __dict__ raise CPython's errors, is_dataclass() is False, and no sequence pattern takes it
import dataclasses
from typing import Any


def main() -> None:
    vals: list[Any] = [{1, 2}, frozenset([3])]
    for v in vals:
        names = dir(v)
        print(len(names), "add" in names, "union" in names, names == sorted(names))
        try:
            print(vars(v))
        except TypeError as e:
            print("TypeError", e)
        try:
            print(v.__dict__)
        except AttributeError as e:
            print("AttributeError", e)
        print(dataclasses.is_dataclass(v))
        match v:
            case [a, *rest]:
                print("sequence", a, rest)
            case _:
                print("no sequence")


main()
