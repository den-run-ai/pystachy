# pystachy: dynamic-any
# Closed numeric functions read their typed numeric lists' plain slots (#1986): a list they build
# and keep, or only read numbers from, needs no item objects. One that may return an item, directly
# or through a loop's variable, or keeps one as Any keeps the objects CPython would.
from typing import Any


def built(n: int) -> int:
    xs: list[int] = []
    for i in range(n):
        xs.append(i * 3 + 1000)
    xs[0] = n
    t = 0
    for x in xs:
        if x > 0:
            t += x % 7
    return t + len(xs) + xs[-1]


def grown(n: int) -> int:
    xs = [n]
    c = 0
    for x in xs:
        if x > 0:
            xs.append(x - 1)
        c += 1
    return c


def summed(xs: list[float]) -> float:
    t = 0.0
    for x in xs:
        t += x
    return t + xs[0]


def shown(xs: list[int]) -> None:
    for x in xs:
        print("item", x)
    print("first", xs[0] + 0, "last", xs[-1])


def item(xs: list[int]) -> int:
    return xs[0]


def last(xs: list[int]) -> int:
    y = 0
    for x in xs:
        y = x
    return y


def kept(xs: list[int]) -> bool:
    a: Any = xs[0]
    b: Any = xs[1]
    return a is b


def missing(n: int) -> int:
    xs = [1, 2]
    return xs[n] + 1


n0: Any = int("1000")
ys: list[int] = [n0, int("1001"), int("1002")]
ys.append(ys[0])
print(built(10), grown(3), summed([1.5, 2.25]))
shown(ys)
held: Any = item(ys)
print("returned item", held is n0)
held = last(ys)
print("returned loop variable", held is n0)
print("kept", kept([ys[0], ys[3]]), kept([ys[1], ys[0]]))
held = ys[3]
print("after calls", held is n0)
try:
    print(missing(5))
except IndexError as e:
    print("IndexError", e)
print(missing(-1))
