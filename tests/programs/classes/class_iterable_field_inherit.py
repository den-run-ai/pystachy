# A class that derives from one declaring an Iterable field takes Iterable parameters in its own
# __init__ the same way (#1404): no template, so the classes share variables and containers.
import typing
import collections.abc
from typing import Iterable, Iterator


class Base:
    span: "Iterable[int]"
    names: typing.Iterable[str]
    weights: collections.abc.Iterable[float]
    extra: Iterable[int] | None
    rows: list[Iterable[int]]

    def __init__(self, span: "Iterable[int]", names: typing.Iterable[str], weights: collections.abc.Iterable[float], extra: Iterable[int] | None = None) -> None:
        self.span = span
        self.names = names
        self.weights = weights
        self.extra = extra
        self.rows = [span, [1, 2], (3,)]

    def items(self) -> list[int]:
        return list(self.span)


class Sub(Base):
    def __init__(self, span: Iterable[int], add: int) -> None:
        super().__init__(span, "ab", (1.5,))
        self.add = add

    def items(self) -> list[int]:
        return [x + self.add for x in self.span]


class Keeps(Base):
    pass


class Walker:
    # (an Iterator field holds a generator, as it did; the Iterable field beside it the interface)
    it: Iterator[int]
    seen: Iterable[int]

    def __init__(self, it: Iterator[int], seen: Iterable[int]) -> None:
        self.it = it
        self.seen = seen

    def take(self) -> int:
        return next(self.it)


def total(xs: Iterable[int]) -> int:
    return sum(xs)


def count(n: int) -> Iterator[int]:
    for i in range(n):
        yield i + 100


objs: list[Base] = [Base([1, 2], ["q"], [0.5], [9]), Sub((3, 4), 10), Keeps(range(2), ("k",), [2.0, 4.0])]
for o in objs:
    print(type(o).__name__, o.items(), total(o.span), list(o.names), list(o.weights), [list(r) for r in o.rows])
    print(o.extra is None, list(o.extra) if o.extra is not None else None, getattr(o, "span"), hasattr(o, "names"))
s = Sub([5], 1)
print(s.items(), s.add, list(s.span), vars(s), isinstance(s, Base))
print(objs[0].span == [1, 2], objs[0].span != [1, 2], objs[1].span == objs[0].span, objs[2].span == range(2), objs[1].span == (3, 4))
w = Walker(count(2), [7])
print(w.take(), w.take(), list(w.seen))
try:
    w.take()
except StopIteration:
    print("stop")
v = Walker(count(3), (8, 9))
print(v.take(), sum(v.seen))
v.it.close()
print(list(v.it), list(v.seen))
