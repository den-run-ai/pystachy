# list.extend() and set.update() of a generator object into an empty list or set whose items'
# type the call decides take each item as it is yielded, as CPython does: the items before a
# raise stay (#1841). A generator held in a variable, or in an Any variable, and a local list or
# set too; the list or set then has the generator's item type.
from typing import Any, Iterator


def gen() -> Iterator[int]:
    yield 1
    yield 2
    raise ValueError("stop")


def words(n: int) -> Iterator[str]:
    for i in range(n):
        yield "w" + str(i)
    raise KeyError("k")


def fine() -> Iterator[float]:
    yield 0.5
    yield 1.5


xs = []
try:
    xs.extend(gen())
except ValueError as e:
    print("ValueError", e)
xs.append(3)
print(xs)
s = set()
try:
    s.update(gen())
except ValueError:
    pass
s.add(5)
print(sorted(s))
g = words(2)
ws = []
try:
    ws.extend(g)
except KeyError as e:
    print("KeyError", e)
print(ws, [w.upper() for w in ws])
a: Any = []
it: Any = gen()
try:
    a.extend(it)
except ValueError:
    pass
print(a)
fs = []
fs.extend(fine())
fs.append(2.5)
print(fs)


def local() -> None:
    ys = []
    try:
        ys.extend(words(3))
    except KeyError:
        pass
    t = set()
    try:
        t.update(words(1))
    except KeyError:
        pass
    print(ys, sorted(t))


local()
