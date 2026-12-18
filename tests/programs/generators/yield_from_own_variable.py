# yield from a generator expression whose variable has the name of a local: what the expression
# learns of its own variable says nothing of the local after it
from typing import Generator


def twice(x: str | None, pairs: list[tuple[str | None, str]]) -> Generator[int, None, None]:
    yield from (len(x) for x, x in pairs)
    try:
        yield len(x)
    except TypeError:
        yield -1


def later(x: str | None, opts: list[str | None]) -> Generator[int, None, None]:
    yield from (len(x) for x in opts for y in [0, 1] for x in ["abc"] * len([x]))
    try:
        yield len(x)
    except TypeError:
        yield -1


print(list(twice(None, [(None, "ab")])), list(twice("hello", [(None, "ab")])))
print(list(later(None, ["q", None])), list(later("hello", ["q", None])))
