from typing import Callable, ClassVar


class C:
    f: ClassVar[Callable[[int], int] | None] = None

    def __init__(self) -> None:
        self.g: Callable[[int], int] | None = None


def neg(o: object, x: int = 0) -> int:
    return -x


c = C()
print(c.f is None, c.g is None)
C.f = neg
c.g = neg
f = c.f
g = c.g
if f is not None and g is not None:
    print(f(5), g(5))
C.f = abs
h = c.f
if h is not None:
    print(h(-5))
