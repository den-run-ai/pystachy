# A closure tests a variable of the function around it, then a call (the owner is a generator
# that binds the variable again: T1) or its own yield (T2) makes the test stale, and it reads the
# variable into a local (#2276). v0.14.0 compiled these: the owner binds another value of the
# same type, so the narrowed read was right. The stale read is tested again where it is read and
# keeps the narrowed type, so a local it fills, and what that local reaches, compile as before.
from typing import Iterator
LOG: list[str] = []


def note() -> None:
    LOG.append("n")


def add1(v: int) -> int:
    return v + 1


def tstr(s: str) -> str:
    return s + "!"


def t1_local() -> Iterator[int]:
    x: int | None = 3

    def get() -> int:
        if x is not None:
            note()
            y = x
            return add1(y)
        return 0
    yield get()
    x = 4
    yield get()


def t2_local() -> list[int]:
    x: int | None = 3

    def gen() -> Iterator[int]:
        if x is not None:
            yield 0
            y = x
            yield add1(y)
    g = gen()
    out = [next(g)]
    x = 4
    out.extend(g)
    return out


def t1_returned() -> Iterator[int]:
    x: int | None = 3

    def get() -> int:
        if x is not None:
            note()
            y = x
            return y
        return 0
    yield get()
    x = 4
    yield get()


def t1_in_a_loop() -> Iterator[int]:
    x: int | None = 3

    def get() -> int:
        t = 0
        if x is not None:
            note()
            for i in range(2):
                y = x
                t += add1(y)
        return t
    yield get()
    x = 4
    yield get()


def t1_chosen() -> Iterator[int]:
    x: int | None = 3

    def get() -> int:
        if x is not None:
            note()
            y = x if LOG else 0
            return add1(y)
        return 0
    yield get()
    x = 4
    yield get()


def t1_str() -> Iterator[str]:
    x: str | None = "ab"

    def get() -> str:
        if x is not None:
            note()
            y = x
            return tstr(y)
        return ""
    yield get()
    x = "cd"
    yield get()


def loop_owner(items: list[int]) -> Iterator[int]:
    cur: int | None = None

    def get() -> int:
        if cur is not None:
            note()
            c = cur
            return add1(c) + add1(cur)
        return 0
    for it in items:
        cur = it
        yield get()


print(list(t1_local()), t2_local(), list(t1_returned()))
print(list(t1_in_a_loop()), list(t1_chosen()), list(t1_str()))
print(list(loop_owner([1, 5])), len(LOG))
