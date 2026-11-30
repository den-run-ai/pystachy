# pystachy: dynamic-any
# A list or dict that a builtin makes (str.split(), list(), sorted(), dict(), copy(), slices,
# +, *, |, dict.fromkeys(), {**d}) is new: where it flows into Any storage it holds the boxes of
# its items, as a display there does, and the typed source it came from is not changed
from typing import Any


class Point:
    def __init__(self, x: int) -> None:
        self.x = x

    def __repr__(self) -> str:
        return f"Point({self.x})"


class Holder:
    def __init__(self) -> None:
        self.v: Any = None


def show(label: str, e: Any) -> None:
    print(label, type(e).__name__, e)


def grow(a: Any) -> int:
    a.append("+")
    return len(a)


def parts(s: str) -> Any:
    return s.split(",")


def strings() -> None:
    s = "a,b,,c"
    text = "one\ntwo\n"
    e: Any = s.split(",")
    e.append(1)
    show("split", e)
    show("rsplit", "x y z".rsplit(None, 1))
    show("splitlines", text.splitlines())
    show("list(str)", list("abc"))
    show("sorted(str)", sorted("cab"))
    show("returned", parts(s))
    print("argument", grow(s.split(",")))


def lists() -> None:
    names = ["b", "a", "c"]
    floats = [2.5, 1.5]
    points = [Point(1), Point(2)]
    e: Any = names[1:]
    e.append(0)
    show("slice", e)
    show("step", names[::-1])
    show("concat", names + ["z"])
    show("repeat", names * 2)
    show("copy", names.copy())
    show("list", list(names))
    show("sorted", sorted(names))
    show("floats", sorted(floats))
    show("points", points[:])
    show("zip", list(zip(names, floats)))
    show("enumerate", list(enumerate(names)))
    f: Any = points[:]
    f.append(None)
    print("same items", f[0] is points[0], len(f), len(points))
    print("identity", f is points, f is not points, f is names, names is not f)
    print("source", names, floats, points)


def dicts() -> None:
    counts = {"a": 1, "b": 2}
    e: Any = dict(counts)
    e["c"] = "three"
    show("dict", e)
    show("copy", counts.copy())
    show("pairs", dict([("x", 1.5), ("y", 2.5)]))
    show("zip", dict(zip(["p", "q"], [Point(3), Point(4)])))
    show("union", counts | {"z": 26})
    show("star", {**counts, "d": 4})
    show("fromkeys", dict.fromkeys(["k", "l"], 0))
    show("fromkeys None", dict.fromkeys(["k", "l"]))
    show("tuple keys", {(1, "a"): "x"}.copy())
    show("keys", sorted(counts.keys()))
    print("source", counts)


def stores() -> None:
    s = "u v"
    xs: list[Any] = []
    xs.append(s.split())
    xs[0].append(1)
    d: dict[str, Any] = {}
    d["k"] = sorted(["n", "m"])
    d["k"].append(2)
    h = Holder()
    h.v = s.split() + ["w"]
    h.v.append(3)
    pick: Any = s.split() if len(s) > 1 else None
    print(xs, d, h.v, pick)


strings()
lists()
dicts()
stores()
