# A := in the generator expression of a yield from that binds a name to itself (x := x) leaves
# the name the value it was, so what isinstance() showed of it holds after the yield from
from typing import Iterator


class T:
    def __init__(self) -> None:
        self.a = 1


class P(T):
    def __init__(self) -> None:
        super().__init__()
        self.n = 5


def g(x: T) -> Iterator[int]:
    if isinstance(x, P):
        yield from ((x := x).a + i for i in range(2))
        yield x.n


print(list(g(P())), list(g(T())))
