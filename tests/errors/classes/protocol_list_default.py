# error: C.add() does not implement Collector.add(): its parameter 'into' has another default value, and a call through the protocol that leaves 'into' out passes the protocol's default (CPython passes nothing; give both the same literal default) (making the table of C as Collector (for add), converted at tests/errors/classes/protocol_list_default.py:21)
from typing import Protocol


class Collector(Protocol):
    def add(self, x: int, into: list[int] = []) -> list[int]: ...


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
