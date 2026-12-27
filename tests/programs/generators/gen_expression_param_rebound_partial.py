# A stored generator expression that has yielded some items reads a rebound parameter's new value
# for the rest (#2265), also where the function that made it is a generator itself.
from collections.abc import Iterator


def resumed(n: int) -> list[int]:
    g = (x + n for x in [1, 2, 3])
    out = [next(g)]
    n = 100
    out.extend(g)
    return out


def delegating(n: int) -> Iterator[int]:
    g = (x + n for x in [1, 2, 3])
    yield next(g)
    n = 100
    yield from g


print(resumed(5))
print(list(delegating(5)))
