# A closure tests a variable of a generator function around it, then calls code that resumes
# that generator, which binds the variable to None, and reads the variable: CPython's len()
# raises TypeError. The read takes the variable's own type there (specs.py's STALE), so the
# result is CPython's, and the IR check does not take the test as holding (#2277's negative
# control: only a cell whose owner cannot run during the call keeps its facts).
from collections.abc import Callable, Iterator

OWNERS: list[Iterator[Callable[[], int]]] = []


def resume() -> None:
    next(OWNERS[0])


def owner() -> Iterator[Callable[[], int]]:
    n: str | None = "ab"

    def g() -> int:
        if n is not None:
            resume()
            return len(n)
        return -1

    yield g
    n = None
    yield g


o = owner()
OWNERS.append(o)
f = next(o)
try:
    print(f())
except TypeError as e:
    print("TypeError", e)
print(f())
