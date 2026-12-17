# isinstance() narrows an attribute only until something may store it: a match on the attribute
# after a call that stores it, or after a store through another name for its object, finds the
# class the attribute holds then, not the one isinstance() saw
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

    def after_call(self) -> int:
        if isinstance(self.r, Point):
            swap(self)
            match self.r:
                case Point():
                    return self.r.x
                case _:
                    return self.r.read()
        return -1

    def after_alias(self) -> int:
        if isinstance(self.r, Point):
            h = self
            h.r = Other()
            match self.r:
                case Point():
                    return self.r.x
                case _:
                    return self.r.read()
        return -1

    def after_both(self, other: "Holder") -> int:
        # (other may be self)
        if isinstance(self.r, Point):
            other.r = Point(self.r.x + 1)
            match self.r:
                case Point(x=v):
                    return v * 10 + self.r.x
                case _:
                    return self.r.read()
        return -1


def swap(h: Holder) -> None:
    h.r = Other()


def outside(h: Holder) -> int:
    if isinstance(h.r, Point):
        swap(h)
        match h.r:
            case Point():
                return h.r.x
            case _:
                return h.r.read()
    return -1


print(Holder(Point(3)).after_call(), Holder(Other()).after_call())
print(Holder(Point(4)).after_alias(), Holder(Other()).after_alias())
a = Holder(Point(5))
print(a.after_both(a), a.after_both(Holder(Point(9))), Holder(Other()).after_both(a))
print(outside(Holder(Point(6))), outside(Holder(Other())))
