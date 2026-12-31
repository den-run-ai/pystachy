# An int that a generator yields, stored into a union or an Optional: next(), send(), a for
# statement, a comprehension and a delegating generator read it, at module level, in a function
# and in a method. The IR check had no payload type for the item's word and stopped these.
from typing import Generator


def gen() -> Generator[int, None, int]:
    yield 1
    yield 2
    return 3


def outer() -> Generator[int, None, None]:
    yield from gen()


g = gen()
x: int | str = next(g)
print(x)
x = g.send(None)
print(x)


def f() -> None:
    h = gen()
    y: int | None = next(h)
    print(y)
    for v in h:
        z: int | str | None = v
        print(z)
    zs: list[int | str] = [w for w in gen()]
    print(zs)
    d: int | float = next(outer())
    print(d)


class K:
    def m(self) -> None:
        for v in outer():
            u: int | str = v
            print(u)


f()
K().m()
