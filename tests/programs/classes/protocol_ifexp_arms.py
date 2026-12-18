# A conditional expression whose arms are objects of classes that neither's type
# holds, where a protocol is expected: each arm becomes the protocol's value (#2145)
from typing import Optional, Protocol


class Reader(Protocol):
    def read(self) -> int: ...


class Point:
    def __init__(self, n: int) -> None:
        print("Point", n)
        self.n = n

    def read(self) -> int:
        self.n += 1
        return self.n


class Other:
    def __init__(self) -> None:
        print("Other")

    def read(self) -> int:
        return -1


class Base:
    def read(self) -> int:
        return 0


class Left(Base):
    def read(self) -> int:
        return 1


class Right(Base):
    def read(self) -> int:
        return 2


def make(n: int) -> Reader:
    return Point(n) if n > 0 else Other()


def flipped(n: int) -> Reader:
    return Other() if n > 0 else Point(n)


def siblings(n: int) -> Reader:
    return Left() if n > 0 else Right()


def derived_first(n: int) -> Reader:
    return Left() if n > 0 else Base()


def nested(n: int) -> Reader:
    return Left() if n == 0 else Point(n) if n == 1 else Other()


def maybe(n: int) -> Optional[Reader]:
    return Point(n) if n > 0 else Other()


def given(n: int, r: Reader) -> Reader:
    return Point(n) if n > 0 else r


def twice(r: Reader) -> int:
    return r.read() + r.read()


for n in [0, 1, 2]:
    print(make(n).read(), flipped(n).read(), siblings(n).read(), derived_first(n).read(), nested(n).read())
    m = maybe(n)
    print(m.read() if m is not None else None, given(n, Left()).read())
    r: Reader = Point(n) if n > 0 else Other()
    print(r.read(), twice(Point(n) if n > 0 else Other()), twice(Other() if n > 0 else Point(n)))
    readers: list[Reader] = []
    readers.append(Point(n) if n % 2 == 0 else Other())
    print([x.read() for x in readers])
p = Point(10)
q: Reader = p if len("x") > 0 else Other()
print(q.read(), p.n, q.read(), p.n)
