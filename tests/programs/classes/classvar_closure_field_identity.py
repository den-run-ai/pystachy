# A closure that a class attribute holds as its objects' default binds to each object, as
# CPython binds it, even where calling the bound closure is not supported (*args: int cannot
# take the object): reads from two objects compare unequal, and reads of one object through
# its base and its own class compare equal. An instance assignment stores the closure as is.
# (Two reads of one object's default compare identical by is: tests/deviations/classvar_bound_read_is.py.)
from typing import Callable


def make(n: int) -> Callable[[int], int]:
    def inner(*args: int) -> int:
        return n + len(args)
    return inner


class H:
    go: Callable[[int], int] = make(10)


class K(H):
    go: Callable[[int], int] = make(20)


def read(h: H) -> Callable[[int], int]:
    return h.go


a = H()
b = H()
k = K()
print(a.go == a.go, a.go == b.go, read(k) == k.go, read(k) == read(a))
b.go = make(5)
print(b.go(1), a.go == b.go, b.go == b.go, b.go is b.go)
