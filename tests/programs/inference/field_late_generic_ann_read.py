from typing import Generic, Protocol, TypeVar

T = TypeVar("T")


class Q(Generic[T]):
    def __init__(self, x: T) -> None:
        self.x = x


class I(Protocol[T]):
    def get(self) -> Q[T]: ...


class R:
    def get(self) -> Q[int]:
        return Q(7)


class P:
    def __init__(self) -> None:
        self.n = 3

    def put_q(self, v) -> None:
        self.q: Q[int] = v

    def put_i(self, v: R) -> None:
        self.i: I[int] = v


p = P()
p.put_q(Q(5))
p.put_i(R())
print(p.n, p.q.x, p.i.get().x)
