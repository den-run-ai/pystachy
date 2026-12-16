# Each class store selects a new closure, but a saved method holds
# the exact closure and receiver it read before that store.
from typing import Callable, ClassVar


def make(n: int) -> Callable[[], int]:
    def inner(c: "C | None" = None) -> int:
        return n if c is None else c.x + n

    return inner


class C:
    x: int = 1
    go: ClassVar[Callable[[], int]] = make(10)


class D(C):
    pass


def same_receiver(x: C, y: D) -> bool:
    return x.go == y.go


c = D()
saved = c.go
print(saved(), C.go(), c.go(), saved == c.go, c.go == c.go, c.go == D().go)
C.go = make(20)
c.x = 5
print(same_receiver(c, c), same_receiver(D(), c))
print(saved(), C.go(), c.go(), saved == c.go, c.go == c.go, c.go == D().go)
c.go = make(30)
print(saved(), C.go(), c.go(), C().go())
