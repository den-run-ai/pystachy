# A generator closure tests a variable of the function around it, yields, and passes the variable
# to a parameter annotated str; meanwhile the function bound the variable to None (#2276). Only
# a str compiles there, so Pystachy tests the value again and raises TypeError, where CPython
# passes None on and take()'s len() raises TypeError with its own message; see
# docs/language/compatibility.md ("A closure's stale test"). Where the function binds another
# str, the read passes it on: tests/programs/language/closure_rebound_kept.py.
from typing import Iterator


def take(s: str) -> int:
    return len(s)


def f(s: str | None) -> list[int]:
    def gen() -> Iterator[int]:
        if s is not None:
            yield 0
            yield take(s)
    g = gen()
    out = [next(g)]
    s = None
    try:
        out.extend(g)
    except TypeError as e:
        print("TypeError", e)
    return out


print(f("ab"))
