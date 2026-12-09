# deque.extend() and extendleft() append each item as the iterable yields it, as CPython's do: the
# items before a raise stay, from a generator, an iterator object or an Any iterator (#1841).
# d.extend(d) takes a list of the deque's items first; a generator over the deque itself sees
# it change and raises RuntimeError; maxlen still applies to each item.
from collections import deque
from typing import Any, Iterator


def gen() -> Iterator[int]:
    yield 1
    yield 2
    raise ValueError("stop")


class It:
    def __init__(self) -> None:
        self.n = 0

    def __iter__(self) -> "It":
        return self

    def __next__(self) -> int:
        self.n += 1
        if self.n <= 2:
            return self.n * 10
        raise KeyError("k")


d: deque[int] = deque()
try:
    d.extend(gen())
except ValueError as e:
    print("ValueError", e)
print(list(d))
try:
    d.extendleft(gen())
except ValueError:
    pass
print(list(d))
e: deque[int] = deque()
try:
    e.extend(It())
except KeyError as x:
    print("KeyError", x)
try:
    e.extendleft(It())
except KeyError:
    pass
print(list(e))
it: Any = gen()
f: deque[int] = deque([0])
try:
    f.extend(it)
except ValueError:
    pass
print(list(f))
m: deque[int] = deque(maxlen=2)
try:
    m.extend(gen())
except ValueError:
    pass
print(list(m))
z: deque[int] = deque(maxlen=0)
try:
    z.extend(gen())
except ValueError:
    print("drained")
print(list(z))
s: deque[int] = deque([1, 2])
s.extend(s)
s.extendleft(s)
print(list(s))
g: deque[int] = deque([1, 2])
try:
    g.extend(x for x in g)
except RuntimeError as r:
    print("RuntimeError", r)
print(list(g))
