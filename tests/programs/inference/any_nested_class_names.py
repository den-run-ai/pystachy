# pystachy: dynamic-any
# An Any value of a nested class: type(a).__name__ is the class's own name (D), and errors name it
# so, as CPython's do; __qualname__ and repr() keep Outer.D
from typing import Any


class Outer:
    class D:
        def __init__(self) -> None:
            self.n = 1

    class H:
        def __eq__(self, other: object) -> bool:
            return self is other

    class N:
        pass


def names(a: Any) -> None:
    print(type(a).__name__, type(a).__qualname__, type(a).__module__)
    print(type(a), repr(a).split(" object at ")[0])


def read(a: Any) -> None:
    try:
        print(a.zz)
    except AttributeError as ex:
        print(ex)
    try:
        print(getattr(a, "yy"))
    except AttributeError as ex:
        print(ex)


def hashed(a: Any) -> None:
    try:
        print(hash(a))
    except TypeError as ex:
        print(ex)


def search(a: Any) -> None:
    try:
        print(1 in a)
    except TypeError as ex:
        print(ex)


def build(c: Any) -> None:
    try:
        print(type(c(1)).__name__)
    except TypeError as ex:
        print(ex)


def add(a: Any) -> None:
    try:
        print(a + 1)
    except TypeError as ex:
        print(ex)


def less(a: Any) -> None:
    try:
        print(a < 1)
    except TypeError as ex:
        print(ex)


def item(a: Any) -> None:
    try:
        print(a[0])
    except TypeError as ex:
        print(ex)


def size(a: Any) -> None:
    try:
        print(len(a))
    except TypeError as ex:
        print(ex)


names(Outer.D())
read(Outer.D())
hashed(Outer.H())
search(Outer.N())
build(Outer.N)
add(Outer.N())
less(Outer.N())
item(Outer.N())
size(Outer.N())
