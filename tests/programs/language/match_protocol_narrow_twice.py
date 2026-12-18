# Two match statements of one function each narrow their Protocol subject, an attribute's or a
# local's, in their case: the second's narrowing is asked for after the first's began
from typing import Protocol


class Reader(Protocol):
    def read(self) -> int: ...


class Point:
    def __init__(self, x: int) -> None:
        self.x = x

    def read(self) -> int:
        return self.x + 100


class Other:
    def read(self) -> int:
        return 7




class Holder:
    def __init__(self, r: Reader, s: Reader) -> None:
        self.r = r
        self.s = s

    def both(self) -> int:
        total = 0
        match self.r:
            case Point():
                total += self.r.x
        match self.s:
            case Point():
                total += self.s.x * 10
        return total

    def plain(self, p: Reader, q: Reader):
        out = []
        match p:
            case Point():
                out.append(p.x)
        match q:
            case Point():
                out.append(q.x * 10)
        return out


h = Holder(Point(1), Point(2))
print(h.both(), Holder(Other(), Point(3)).both(), Holder(Point(4), Other()).both())
print(h.plain(Point(5), Point(6)), h.plain(Other(), Point(7)), h.plain(Point(8), Other()))
