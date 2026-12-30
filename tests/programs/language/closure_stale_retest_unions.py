# A closure's test of a union variable of the function around it, made stale by a call (the
# owner is a generator, T1) or by the closure's yield (T2) while the owner binds a value the
# test still admits (#2276): an int | str | None tested with 'is not None' and passed on as an
# int | str, and an int | str tested with isinstance(). v0.14.0 compiled these with the
# narrowed type; the stale read is tested again (an optional union, by its None test) and keeps it.
from typing import Iterator
LOG: list[str] = []


def note() -> None:
    LOG.append("n")


def add1(v: int) -> int:
    return v + 1


def tstr(s: str) -> str:
    return s + "!"


def twice(v):
    return v * 2


def show(v: int | str) -> str:
    return "<" + str(v) + ">"


def t1_shown() -> Iterator[str]:
    x: int | str | None = 3

    def get() -> str:
        if x is not None:
            note()
            return show(x)
        return ""
    yield get()
    x = "s"
    yield get()


def t2_shown() -> list[str]:
    x: int | str | None = 3

    def gen() -> Iterator[str]:
        if x is not None:
            yield ""
            yield show(x)
    g = gen()
    out = [next(g)]
    x = "s"
    out.extend(g)
    return out


def t1_annotated() -> Iterator[str]:
    x: int | str | None = 3

    def get() -> str:
        if x is not None:
            note()
            y: int | str = x
            return show(y)
        return ""
    yield get()
    x = "s"
    yield get()


def t2_annotated() -> list[str]:
    x: int | str | None = 3

    def gen() -> Iterator[str]:
        if x is not None:
            yield ""
            y: int | str = x
            yield show(y)
    g = gen()
    out = [next(g)]
    x = "s"
    out.extend(g)
    return out


def int_local() -> Iterator[int]:
    x: int | str = 3

    def get() -> int:
        if isinstance(x, int):
            note()
            y = x
            return add1(y)
        return 0
    yield get()
    x = 5
    yield get()


def int_product() -> Iterator[int]:
    x: int | str = 3

    def get() -> int:
        if isinstance(x, int):
            note()
            z = x * 2
            return add1(z)
        return 0
    yield get()
    x = 5
    yield get()


def int_display() -> Iterator[int]:
    x: int | str = 3

    def get() -> int:
        if isinstance(x, int):
            note()
            ys = [x]
            return add1(ys[0])
        return 0
    yield get()
    x = 5
    yield get()


def int_template() -> Iterator[int]:
    x: int | str = 3

    def get() -> int:
        if isinstance(x, int):
            note()
            return add1(twice(x))
        return 0
    yield get()
    x = 5
    yield get()


def str_local() -> Iterator[str]:
    x: int | str = "ab"

    def get() -> str:
        if isinstance(x, str):
            note()
            y = x
            return tstr(y)
        return ""
    yield get()
    x = "cd"
    yield get()


print(list(t1_shown()), t2_shown(), list(t1_annotated()), t2_annotated())
print(list(int_local()), list(int_product()), list(int_display()), list(int_template()))
print(list(str_local()), len(LOG))
