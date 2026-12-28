# Documented deviation (#2269): a stored generator expression takes the value that a parameter
# has where the expression is written, not the one it has where the generator runs, if a test
# can narrow the parameter's type and the generator's own test of it may be out of date where
# it reads the parameter: in a for clause after an if clause, whose loop runs again once the
# generator has yielded, and in a generator function, which the expression's code may resume.
# CPython reads the parameter when the generator runs: TypeError, then [6], and TypeError again.
# Reading it then with the test's narrowing was a crash.
from collections.abc import Iterator

OWNERS: list[Iterator[int]] = []
MADE: list[Iterator[int]] = []


def loop_after_filter(n: int | None) -> list[int]:
    g = (n + y for x in [1] if n is not None for y in [1, 2])
    out = [next(g)]
    n = None
    try:
        out.extend(g)
    except TypeError as e:
        print("TypeError", e)
    return out


def resume() -> int:
    return next(OWNERS[0])


def generator_owner(n: int | None) -> Iterator[int]:
    g = (resume() + n for x in [1] if n is not None)
    MADE.append(g)
    yield 1
    n = None
    yield 2


print(loop_after_filter(5))
o = generator_owner(5)
OWNERS.append(o)
print(next(o))
try:
    print(list(MADE[0]))
except TypeError as e:
    print("TypeError", e)
