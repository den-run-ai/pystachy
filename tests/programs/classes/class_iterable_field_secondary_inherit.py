from typing import Iterable


class A:
    def __init__(self) -> None:
        self.n = 1


class B:
    xs: Iterable[int]


class M(A, B):
    pass


class C(M):
    def __init__(self, xs: Iterable[int]) -> None:
        A.__init__(self)
        self.xs = xs


c = C([1, 2, 3])
print(sum(c.xs), c.n)
d = C((4, 5))
print(sorted(d.xs))
