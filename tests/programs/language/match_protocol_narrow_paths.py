# A class pattern that matches a Protocol subject read from an attribute narrows the attribute's
# reads in its case, as isinstance() of the attribute does, while nothing can have stored it
from dataclasses import dataclass
from typing import Protocol


class Reader(Protocol):
    def read(self) -> int: ...


@dataclass
class Point:
    x: int

    def read(self) -> int:
        return self.x + 100


class Other:
    def read(self) -> int:
        return 7


class Holder:
    def __init__(self, r: Reader) -> None:
        self.r = r
        self.n = 0

    def get(self) -> int:
        match self.r:
            case Point():
                return self.r.x
            case _:
                return self.r.read()

    def both(self) -> int:
        match self.r:
            case Other():
                return -1
            case Point(x=v):
                self.n = v  # (a store to another attribute)
                return self.r.x * 1000 + self.r.read() + self.n
        return -2

    def each(self) -> list[int]:
        # (the subject is read again on each pass of the loop, after the store that ends the
        # narrowing on the pass before)
        out: list[int] = []
        for i in range(4):
            match self.r:
                case Point():
                    out.append(self.r.x)
                    if i % 2 == 0:
                        self.r = Other()
                case _:
                    out.append(self.r.read())
                    self.r = Point(i * 10)
        return out


class Outer:
    def __init__(self, h: Holder) -> None:
        self.h = h


def param(h: Holder) -> int:
    match h.r:
        case Point():
            return h.r.x
        case _:
            return h.r.read()


def nested(o: Outer) -> str:
    match o.h.r:
        case Point():
            return f"{o.h.r.x} {o.h.r.read()}"
    return "other"


print(Holder(Point(3)).get(), Holder(Other()).get())
print(Holder(Point(4)).both(), Holder(Other()).both())
print(Holder(Point(1)).each(), Holder(Other()).each())
print(param(Holder(Point(5))), param(Holder(Other())))
print(nested(Outer(Holder(Point(6)))), nested(Outer(Holder(Other()))))
