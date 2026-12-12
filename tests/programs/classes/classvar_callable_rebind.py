# A class store changes the fallback for every unshadowed instance.
from typing import Callable, ClassVar


def minus() -> int:
    return -7


def plus() -> int:
    return 7


alias: Callable[[], int] = minus


class Root:
    go: ClassVar[Callable[[], int]] = minus


class C(Root):
    go: ClassVar[Callable[[], int]] = alias


class Child(C):
    pass


class Other(Root):
    go: ClassVar[Callable[[], int]] = lambda: 10


def run(c: Root) -> None:
    try:
        print(c.go())
    except TypeError as exc:
        print(exc)


c = C()
d = Child()
saved = d.go
run(c)
run(d)
C.go = plus
print(C.go(), Child.go())
run(c)
run(d)
run(Other())
try:
    print(saved())
except TypeError as exc:
    print(exc)
c.go = plus
C.go = lambda: 100
run(c)
run(d)


class Length:
    size: ClassVar[Callable[[str], int]] = len

    def measure(self, s: str) -> int:
        return 10 + len(s)


# Builtins and already bound methods keep their original calling convention.
item = Length()
print(item.size("abcd"))
Length.size = lambda s: 1
try:
    print(item.size("abc"))
except TypeError as exc:
    print(exc)
Length.size = item.measure
print(item.size("ab"))
Length.size = len
print(item.size("a"))
