# error: Ellipsis (...) is not supported
from typing import Protocol


class Collector(Protocol):
    def add(self, x: int, into: list[int] = ...) -> list[int]: ...


class C:
    def add(self, x: int, into: list[int] = []) -> list[int]:
        into.append(x)
        return into


def run(c: Collector) -> None:
    a = c.add(1)
    b = c.add(2)
    print(a is b, a)


run(C())
d = C()
print(d.add(3))
