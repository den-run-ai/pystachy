# A closure in a generator function that tests a variable of that function, then calls code that
# resumes the generator, which binds the variable again, and reads the variable (#2276): CPython's
# read finds the new value. Pystachy kept the narrowed type and read None as a str or an int: a
# segmentation fault in v0.13.0 and v0.14.0. A call voids the narrowing of a variable whose owner
# is a generator and may bind it again (specs.py's STALE), in a nested def and in a lambda.
from typing import Callable, Iterator


class Box:
    def __init__(self) -> None:
        self.g: Iterator[int] | None = None


def advance(box: Box) -> int:
    g = box.g
    if g is not None:
        return next(g)
    return 0


def owner(box: Box, out: list[Callable[[], int]]) -> Iterator[int]:
    x: str | None = "abc"

    def f() -> int:
        if x is not None:
            g = box.g
            if g is not None:
                next(g)
            return len(x)
        return -1

    out.append(f)
    yield 1
    x = None
    yield 2


def counter(box: Box, out: list[Callable[[], int]]) -> Iterator[int]:
    n: int | None = 1

    def f() -> int:
        if n is not None:
            advance(box)
            return n + 1
        return -1

    out.append(f)
    yield 1
    n = None
    yield 2


def with_lambda(box: Box, out: list[Callable[[], int]]) -> Iterator[int]:
    s: str | None = "abc"
    out.append(lambda: (advance(box) + len(s)) if s is not None else -1)
    yield 1
    s = None
    yield 2


def run(box: Box, out: list[Callable[[], int]], g: Iterator[int]) -> None:
    box.g = g
    print(next(g))
    try:
        print(out[0]())
    except TypeError as e:
        print("TypeError", e)


def main() -> None:
    box = Box()
    out: list[Callable[[], int]] = []
    run(box, out, owner(box, out))
    box = Box()
    out = []
    run(box, out, counter(box, out))
    box = Box()
    out = []
    run(box, out, with_lambda(box, out))


main()
