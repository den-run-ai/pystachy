# x.__repr__(), x.__str__(), x.__hash__() and x.__bool__() of a builtin value that may be None:
# None defines the four too, so the call answers for None as CPython's does, with repr(None),
# str(None), hash(None) and bool(None), and for a value as it does where x cannot be None (#2258)
from typing import Optional, Union


def ints(x: int | None) -> None:
    print(x.__repr__(), x.__str__(), x.__bool__(), x.__hash__())


def floats(x: Optional[float]) -> None:
    print(x.__repr__(), x.__str__(), x.__bool__(), x.__hash__())


def bools(x: Union[bool, None]) -> None:
    print(x.__repr__(), x.__str__(), x.__bool__(), x.__hash__())


def strs(x: "str | None") -> None:
    print(x.__repr__(), x.__str__(), x.__hash__() == hash(x))


def byteses(x: bytes | None) -> None:
    print(x.__repr__(), x.__str__(), x.__hash__() == hash(x))


def lists(x: list[int] | None) -> None:
    print(x.__repr__(), x.__str__())


def dicts(x: dict[str, int] | None) -> None:
    print(x.__repr__(), x.__str__())


def pairs(x: tuple[int, str] | None) -> None:
    print(x.__repr__(), x.__str__(), x.__hash__() == hash(x))


def runs(x: tuple[int, ...] | None) -> None:
    print(x.__repr__(), x.__str__(), x.__hash__())


def nested(x: list[tuple[int | None, str | None]] | None) -> None:
    print(x.__repr__(), x.__str__())


for i in [3, 0, None, -1]:
    ints(i)
for f in [1.5, None, 0.0]:
    floats(f)
for b in [True, None, False]:
    bools(b)
for s in ["ab", None, ""]:
    strs(s)
for y in [b"xy", None, b""]:
    byteses(y)
for xs in [[1, 2], None, []]:
    lists(xs)
for d in [{"k": 1}, None, {}]:
    dicts(d)
for p in [(1, "a"), None]:
    pairs(p)
for r in [(1, 2, 3), None, ()]:
    runs(r)
for n in [[(1, "a"), (None, None)], None]:
    nested(n)
