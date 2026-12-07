# set.update(), set.difference_update() and list.extend() of a generator take each item as it is
# yielded, as CPython does: the items before a raise stay (a list of them all, made first, lost
# them). Lists, tuples, sets and dicts keep their own paths.
from typing import Iterator


def gen() -> Iterator[int]:
    yield 1
    yield 2
    raise ValueError("stop")


def words() -> Iterator[str]:
    yield "a"
    raise KeyError("k")


s: set[int] = set()
try:
    s.update(gen())
except ValueError as e:
    print("ValueError", e)
print(sorted(s))
d: set[int] = {1, 2, 3}
try:
    d.difference_update(gen())
except ValueError:
    pass
print(sorted(d))
two: set[int] = set()
try:
    two.update([9], gen())
except ValueError:
    pass
print(sorted(two))
xs: list[int] = [0]
try:
    xs.extend(gen())
except ValueError:
    pass
print(xs)
ws: list[str] = []
try:
    ws.extend(words())
except KeyError:
    pass
print(ws)
g = gen()
print(next(g))
rest: set[int] = set()
try:
    rest.update(g)
except ValueError:
    pass
print(sorted(rest))


def most() -> Iterator[int]:
    for i in range(70):
        if i < 30 or i > 34:
            yield i


big = set(range(70))
big.difference_update(most())
print(list(big))
fast: set[int] = set()
fast.update([3, 1], (2,), {7}, {8: 0})
print(sorted(fast))
