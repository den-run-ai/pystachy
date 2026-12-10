# x in t for a tuple of runtime length (tuple[T, ...]) steps through its items in order, as
# CPython's tuplecontains: an item that equals x, also across int, float and bool, makes it
# true; another NaN never does (one shared with the tuple is a deviation: compatibility.md's NaN
# identity); None only as an item that may be None
def ints(ys: tuple[int, ...], x: int) -> None:
    print(x in ys, x not in ys, float(x) in ys, x == 1 and True in ys)


def strs(ys: tuple[str, ...], x: str | None) -> None:
    print(x in ys, "" not in ys)


def floats(ys: tuple[float, ...]) -> None:
    print(1 in ys, 2.5 in ys, float("nan") in ys, True in ys)


def maybe(ys: tuple[int, ...] | None, x: int | None) -> None:
    print(ys is not None and x in ys)


def holes(ys: tuple[str | None, ...], x: str | None) -> None:
    print(x in ys, None in ys)


def mixed(ys: tuple[int, ...], x: int | str) -> None:
    print(x in ys)


def bools(ys: tuple[bool, ...], x: int) -> None:
    print(x in ys)


ints((1, 2, 3), 1)
ints((1, 2, 3), 4)
ints(tuple([5, 6]), 6)
ints((), 0)
strs(("a", "b"), "b")
strs(("a", ""), None)
strs((), "a")
floats((1.0, 2.5, float("nan")))
floats((0.5,))
maybe((1, 2), 2)
maybe((1, 2), None)
maybe(None, 1)
holes(("a", None), None)
holes(("a",), "a")
holes(("a",), "b")
mixed((1, 2), 2)
mixed((1, 2), "2")
bools((True, False), 1)
bools((False,), 1)
bools((False,), 0)
ys = tuple(range(5))
print([i for i in range(7) if i in ys])
