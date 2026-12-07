# pystachy: dynamic-any
# Lists and dicts that become Any values by reference, as boxes the runtime writes boxes into:
# made for an Any variable, held in a typed variable first, and a native int list.
# tools/test_lean_gc.py checks that the collector scans each box's arrays.
from typing import Any


def made() -> Any:
    a: Any = []
    a.append("made")
    a.append([1, "x"])
    return a


def held() -> int:
    xs: list[Any] = []
    a: Any = xs
    a.append("held")
    a.extend(["y", None])
    return len(xs)


def mapped() -> Any:
    a: Any = {}
    a["k"] = "v"
    a[2] = ["w"]
    return a


def ints() -> int:
    ys: list[int] = []
    a: Any = ys
    a.append(3)
    a.append(4)
    return sum(ys)


for _ in range(2):
    print(made(), held(), mapped(), ints())
