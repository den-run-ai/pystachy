# A generator that is exhausted, closed or dropped holds none of its locals, as CPython's frame
# holds none, though it kept them while suspended (#2154). Each generator binds two locals: the
# reads while it is suspended look at one, and the reads after it is gone at the other, each in a
# frame of its own, so no read leaves the object it checks in the frame that reads it afterwards.
# The reads after it is gone first overwrite the stack below them: a word a finished call left
# there may still look like the address of a local (docs/weakref.md)
import gc
import weakref
from collections.abc import Iterator


class Node:
    pass


held: list[weakref.ref[Node]] = []
gone: list[weakref.ref[Node]] = []
inside: list[bool] = []


def alive(i: int) -> bool:
    gc.collect()
    return held[i]() is not None


def scrub(n: int) -> int:
    words = [n, n, n, n, n, n, n, n]
    return n if n == 0 else scrub(n - 1) + len(words)


def dead(i: int) -> bool:
    scrub(40)
    gc.collect()
    return gone[i]() is None


def gen(n: int) -> Iterator[int]:
    i = len(held)
    a = Node()
    b = Node()
    held.append(weakref.ref(a))
    gone.append(weakref.ref(b))
    for k in range(n):
        yield i
        inside.append(alive(i))


def pair() -> Iterator[int]:
    # (small enough that the loop over it may hold its frame: an exception that leaves the loop
    # destroys it there too)
    i = len(held)
    a = Node()
    b = Node()
    held.append(weakref.ref(a))
    gone.append(weakref.ref(b))
    yield i
    yield i


def outer() -> Iterator[int]:
    yield from gen(2)


def exhausted() -> None:
    for i in gen(2):
        print("exhausted, suspended", alive(i))
    print("exhausted, after", dead(i))


def broken() -> None:
    for i in gen(3):
        print("break, suspended", alive(i))
        break
    print("break, after", dead(i))


def bound() -> None:
    g = gen(3)
    for i in g:
        break
    print("bound, suspended", alive(i), not dead(i))
    g.close()
    print("bound, closed", dead(i))


def first() -> int:
    for i in gen(3):
        return i
    return -1


def raising() -> int:
    for i in gen(3):
        raise ValueError(str(i))
    return -1


def returned() -> None:
    print("return, after", dead(first()))


def raised() -> None:
    try:
        raising()
    except ValueError as e:
        i = int(str(e))
    print("raise, after", dead(i))


def caught() -> None:
    try:
        for i in gen(3):
            raise ValueError(str(i))
    except ValueError as e:
        j = int(str(e))
    print("caught, after", dead(j))


def left() -> None:
    try:
        for i in pair():
            raise ValueError(str(i))
    except ValueError as e:
        j = int(str(e))
    print("left, after", dead(j))
    n = len(held)
    try:
        print([k // 0 for k in pair()])
    except ZeroDivisionError:
        print("comprehension raised, after", dead(n))


def consumed() -> None:
    n = len(held)
    print("list", list(gen(2)) == [n, n], dead(n))
    n = len(held)
    print("sum", sum(gen(2)) == 2 * n, dead(n))
    n = len(held)
    print("comprehension", [k for k in gen(2)] == [n, n], dead(n))


def delegated() -> None:
    for i in outer():
        print("yield from, suspended", alive(i))
    print("yield from, after", dead(i))


def closed() -> None:
    g = gen(3)
    i = next(g)
    print("close, suspended", alive(i))
    g.close()
    print("close, after", dead(i), g is not None)


exhausted()
broken()
bound()
returned()
raised()
caught()
left()
consumed()
delegated()
closed()
print("inside", inside)
inside.clear()
for m in gen(2):
    print("module, suspended", alive(m))
print("module, after", dead(m))
for m in gen(3):
    break
print("module break, after", dead(m))
try:
    for m in pair():
        raise ValueError(str(m))
except ValueError as e:
    m = int(str(e))
print("module raise, after", dead(m))
m = len(held)
print("module list", list(gen(2)) == [m, m], dead(m))
m = len(held)
print("module sum", sum(gen(2)) == 2 * m, dead(m))
mg = gen(3)
m = next(mg)
print("module close, suspended", alive(m))
mg.close()
print("module close, after", dead(m))
print("module inside", inside)
