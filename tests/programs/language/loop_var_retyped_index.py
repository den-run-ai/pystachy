# A name bound at two types by two statements is one union variable: an int loop counter, then a
# str. Each loop reads it as an index of a list or a dict, at the type it has there, which the
# typed-IR check proved from the box's tag only where the index was not a list's: it held a list
# index to the list's item type, and warned (rt interprets payload as str without its tag proof).
import contextlib


def loops(kws: list[str], names: list[str]) -> None:
    for j in range(len(kws)):
        print(kws[j].upper())
    for j in names:
        print(j)


def keys_then_counter(d: dict[str, int], xs: list[str]) -> None:
    for j in ["a", "b"]:
        print(d[j])
    for j in range(2):
        print(xs[j])


def other_bindings(xs: list[str]) -> None:
    j, k = 1, 0
    print(xs[j], k)
    with contextlib.nullcontext(2) as j:
        print(xs[j])
    if (j := 0) is not None:
        print(xs[j])
    for j in ["p", "q"]:
        print(j + "!")


class C:
    def __init__(self) -> None:
        self.j: int | str = 1


def field(xs: list[str]) -> None:
    c = C()
    j = c.j
    if isinstance(j, int):
        print(xs[j])


loops(["a", "b"], ["x"])
keys_then_counter({"a": 10, "b": 20}, ["x", "y"])
other_bindings(["x", "y", "z"])
field(["x", "y"])
