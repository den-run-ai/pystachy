# := in a generator expression made a generator binds the variable where the expression is, as the
# generator runs (#2070): a function's variable through the generator's closure, and module code's
# or a declared global's as a global. Consumers that run the expression at once are unchanged.
from collections.abc import Callable, Iterator


def outer() -> int:
    y = 1
    gen = ((y := i) for i in [100])
    next(gen)
    return y


def lazy(xs: list[int]) -> list[int]:
    y = 0
    g = ((y := x) for x in xs)
    out = [y]
    next(g)
    out.append(y)
    for _ in g:
        out.append(y)
    return out


def loop() -> list[int]:
    y = 1
    out: list[int] = []
    for v in ((y := i * 2) for i in [3, 4]):
        out.append(v + y)
    out.append(y)
    return out


def narrowed(xs: list[int]) -> int:
    y: int | None = None
    for _ in ((y := x) for x in xs):
        pass
    if y is not None:
        return y * 2
    return -1


def escapes() -> tuple[Iterator[int], Callable[[], int]]:
    y = 0
    g = ((y := i * i) for i in range(4))
    return g, lambda: y


def nested() -> list[int]:
    y = 10
    seen: list[int] = []

    def step() -> None:
        nonlocal y
        g = ((y := y + i) for i in [1, 2])
        seen.append(next(g))

    step()
    seen.append(y)
    step()
    seen.append(y)
    return seen


def in_generator(xs: list[int]) -> Iterator[int]:
    last = -1
    for v in ((last := x) for x in xs if x % 2 == 0):
        yield v + last
    yield last


class Counter:
    def __init__(self) -> None:
        self.total = 0

    def run(self, xs: list[int]) -> int:
        acc = 0
        for v in ((acc := acc + x) for x in xs):
            self.total += v
        return acc


def pair(xs: list[int]) -> tuple[int, int]:
    a = 0
    b = 0
    g = ((a := x, b := -x) for x in xs)
    for _ in g:
        pass
    return a, b


def declared(xs: list[int]) -> int:
    global G
    g = ((G := x) for x in xs)
    next(g)
    return G


def unread(xs: list[int]) -> int:
    t = 0
    for v in ((last := x) for x in xs):
        t += v
    return t


def inline(xs: list[int]) -> int:
    t = 0
    s = sum((t := t + x) for x in xs)
    return s * 100 + t


G = 0
print(outer())
print(lazy([7, 8, 9]))
print(loop())
print(narrowed([3, 4]), narrowed([]))
g, get = escapes()
print(get(), list(g), get())
print(nested())
print(list(in_generator([1, 2, 3, 4, 5])))
c = Counter()
print(c.run([1, 2, 3]), c.total)
print(pair([1, 2, 3]))
print(declared([9, 10]), G)
print(unread([1, 2]))
print(inline([1, 2, 3]))
total = 0
gm = ((total := total + i) for i in [1, 2, 3])
print(total)
print(list(gm), total)
w = 5
gw = ((w := i) for i in [7])
print(w)
next(gw)
print(w)
