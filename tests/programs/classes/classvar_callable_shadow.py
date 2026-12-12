# An instance assignment does not unbind a method already read. The class
# function should see the extra receiver even if an argument replaces it.
from typing import Callable, ClassVar, Protocol


def minus() -> int:
    print("minus")
    return -7


def plus(x: int) -> int:
    print("plus")
    return x + 7


alias: Callable[[], int] = minus


class P(Protocol):
    def go(self) -> int: ...


class C:
    go: ClassVar[Callable[[], int]] = minus
    same: ClassVar[Callable[[], int]] = alias
    add: ClassVar[Callable[[int], int]] = plus
    fn: ClassVar[Callable[[], int]] = lambda: 42


class D(C):
    pass


def replace(c: C) -> int:
    print("replace")
    c.add = plus
    return 5


def run(p: P) -> None:
    try:
        print(p.go())
    except TypeError as exc:
        print(exc)


c = D()
saved = c.go
print(saved == c.same, saved == D().go)
run(c)
c.go = minus
c.same = minus
run(c)
print(saved == c.go, c.same == c.go)
try:
    print(saved())
except TypeError as exc:
    print(exc)
try:
    print(c.add(replace(c)))
except TypeError as exc:
    print(exc)
print(c.add(5))
try:
    print(c.fn())
except TypeError as exc:
    print(exc)
c.fn = lambda: 99
print(c.fn())
print(C.go(), C.add(2), C.fn())
