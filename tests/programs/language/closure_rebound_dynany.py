# pystachy: dynamic-any
# In a module that opts in to dynamic Any, a generator closure tests a captured Any with
# isinstance(), yields, and reads it after the function around it bound it to an int (#2276).
# Pystachy read the payload as a str's: a segmentation fault in v0.14.0. The read after the
# yield is of the Any value, whose len() raises CPython's TypeError.
from typing import Any, Iterator


def pick(n: int) -> Any:
    return "s" + str(n) if n % 2 else n


def f(n: int) -> list[Any]:
    s = pick(n)

    def gen() -> Iterator[Any]:
        if isinstance(s, str):
            yield 0
            yield len(s)
    g = gen()
    out: list[Any] = [next(g)]
    s = pick(2)
    try:
        out.extend(g)
    except TypeError as e:
        print("TypeError", e)
    return out


print(f(1))
