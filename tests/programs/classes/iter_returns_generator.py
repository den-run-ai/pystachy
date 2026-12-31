# An __iter__ that returns a generator (itertools.chain(...), a generator expression, one it holds)
# returns an iterator, as CPython's generators are: every way of iterating the object takes what it
# yields, and a held generator is exhausted after the first loop over it
import itertools
from collections.abc import Iterator


class Chain:
    def __init__(self, a: list[int], b: list[int]) -> None:
        self.a = a
        self.b = b

    def __iter__(self) -> Iterator[int]:
        return itertools.chain(self.a, self.b)


class Expr:
    def __init__(self, a: list[int]) -> None:
        self.a = a

    def __iter__(self) -> Iterator[int]:
        return (x * 10 for x in self.a)


class Held:
    def __init__(self) -> None:
        self.g = (i for i in range(3))

    def __iter__(self) -> Iterator[int]:
        return self.g


c = Chain([1, 2], [3])
print(list(c), sum(c), sorted(c, reverse=True), 2 in c, 9 in c)
it = iter(c)
print(next(it), next(it), list(it))
print(list(zip(c, c)), list(enumerate(c)))
a, b, d = c
print(a, b, d, [*c])
e = Expr([1, 2])
print(list(e), max(e), tuple(e))
h = Held()
print(list(h), list(h))
for x in itertools.chain(c, e):
    print(x, end=" ")
print()
