# pystachy: dynamic-any
# A range holds its int arguments themselves: range(x).stop is x, as are start and step; a bool
# argument becomes an int.
from typing import Any


class Box:
    def __init__(self, v: int) -> None:
        self.v = v


def stop(x: int) -> Any:
    return range(x).stop


def parts(x: int, y: int, s: int) -> None:
    r = range(x, y, s)
    a: Any = x
    b: Any = y
    c: Any = s
    print(r.start is a, r.stop is b, r.step is c, len(r))


x = int("10000000000")
b: Any = x
print(stop(x) is b)
parts(x, x * 3, x + 2)
parts(-x, x, int("4000000000"))
box = Box(x)
f: Any = box.v
print(range(box.v).stop is f, range(box.v, 0, -box.v).start is f)
r = range(True, 5)
print(type(r.start).__name__, r.start, range(1000, 2000).start == 1000)
a: Any = int("20000000000")
print(range(a).stop is a, range(a, a).start is a)
