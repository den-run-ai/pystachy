# pystachy: dynamic-any
# hasattr(), getattr() and setattr() of a typed object with an attribute name held in Any: the name
# is used as the str it holds once every argument is evaluated, else CPython's TypeError
from typing import Any


class C:
    def __init__(self) -> None:
        self.x = 1


class S:
    __slots__ = ("x",)

    def __init__(self) -> None:
        self.x = "a"


def arg(v: Any) -> Any:
    print("arg", v)
    return v


def sarg(v: str) -> str:
    print("sarg", v)
    return v


def reads(t: C, name: Any, other: Any) -> None:
    print(getattr(t, name), hasattr(t, name), hasattr(t, other), getattr(t, other, "d"))


def write(s: S, name: Any) -> None:
    setattr(s, name, "b")
    print(s.x)


def bad_getattr(t: C, bad: Any) -> None:
    try:
        print("getattr", getattr(t, bad, arg("default")))
    except TypeError as e:
        print("getattr TypeError:", e)


def bad_hasattr(t: C, bad: Any) -> None:
    try:
        print("hasattr", hasattr(t, bad))
    except TypeError as e:
        print("hasattr TypeError:", e)


def bad_setattr(s: S, bad: Any) -> None:
    try:
        setattr(s, bad, sarg("c"))
    except TypeError as e:
        print("setattr TypeError:", e)


def missing(t: C, other: Any) -> None:
    try:
        print("missing", getattr(t, other))
    except AttributeError as e:
        print("missing AttributeError:", e)


t = C()
s = S()
name: Any = "x"
other: Any = "y"
bad: Any = 5
reads(t, name, other)
write(s, name)
bad_getattr(t, bad)
bad_hasattr(t, bad)
bad_setattr(s, bad)
missing(t, other)
