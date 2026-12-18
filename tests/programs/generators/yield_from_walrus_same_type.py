# A := in the generator expression of a yield from that binds a name to a variable of the type
# a test narrowed the name to leaves it of that type, so the test's fact holds after the
# yield from, whether the generator expression ran its := or not (#2233)
from typing import Iterator


def twice(n: int) -> int:
    return n * 2


def shout(s: str) -> str:
    return s.upper()


def number(n: int | None, xs: list[int]) -> Iterator[int]:
    if n is None:
        return
    yield from (i for i in xs if (n := i))
    yield twice(n)


def text(s: str | None, xs: list[str]) -> Iterator[str]:
    if s is None:
        return
    yield from (x for x in xs if (s := x))
    yield shout(s)


def clauses(n: int | None, xss: list[list[int]], r: int) -> Iterator[int]:
    # the variables of both for clauses, and one of the function
    if n is None:
        return
    yield from ((n := i) + (n := r) for xs in xss if (n := r) for i in xs)
    yield twice(n)


class T:
    def __init__(self, a: int) -> None:
        self.a = a


class P(T):
    def __init__(self, a: int) -> None:
        super().__init__(a)
        self.n = 0


def poke(p: P) -> int:
    p.n += 111
    return p.n


def subclass(t0: T, ps: list[P]) -> Iterator[int]:
    x: T = t0
    if isinstance(x, P):
        yield from ((x := q).a for q in ps)
        yield poke(x)


print(list(number(3, [5, 6])), list(number(3, [])), list(number(None, [1])))
print(list(text("a", ["c", "d"])), list(text("a", [])))
print(list(clauses(3, [[1, 2], [], [4]], 10)), list(clauses(3, [], 10)))
print(list(subclass(P(0), [P(7), P(8)])), list(subclass(P(0), [])), list(subclass(T(0), [P(1)])))
