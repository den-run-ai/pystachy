# pystachy: dynamic-any
# An iterable assigned to a slice of a bytearray held in Any is read one item at a time, each
# item checked to be a byte before the next is asked for, as CPython's bytearray(v) reads it: a
# generator stops at its first bad item, typed or held in Any (#2121, #2203 review).
from typing import Any, Iterator


def make(s: bytes) -> Any:
    return bytearray(s)


def big():
    yield 65
    yield 300
    print("not reached")
    yield 66


def text() -> Iterator[Any]:
    yield 65
    yield "b"
    print("not reached")
    yield 66


def big_any() -> Any:
    return big()


class Two:
    def __init__(self, first: int) -> None:
        self.first = first

    def __iter__(self):
        print("iter")
        yield self.first
        print("second")
        yield 66


def typed_gen() -> None:
    ba = make(b"xyz")
    try:
        ba[0:1] = big()
    except ValueError as e:
        print("ValueError", e)
    print(ba)


def any_gen() -> None:
    ba = make(b"xyz")
    try:
        ba[0:1] = big_any()
    except ValueError as e:
        print("ValueError", e)
    print(ba)


def str_item() -> None:
    ba = make(b"xyz")
    try:
        ba[1:2] = text()
    except TypeError as e:
        print("TypeError", e)
    print(ba)


def objects() -> None:
    ba = make(b"xyz")
    ba[1:2] = Two(65)
    print(ba)
    o: Any = Two(67)
    ba[0:0] = o
    print(ba)
    try:
        ba[0:1] = Two(256)
    except ValueError as e:
        print("ValueError", e)
    print(ba)


def others() -> None:
    ba = make(b"xyz")
    ba[0:1] = (x + 1 for x in [64, 65])
    print(ba)
    ba[0:1] = (70, 71)
    print(ba)
    ba[0:1] = {72: "h"}
    print(ba)
    try:
        ba[0:1] = (300, "x")
    except ValueError as e:
        print("ValueError", e)
    print(ba)


typed_gen()
any_gen()
str_item()
objects()
others()
