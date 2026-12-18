# error: argument 1 of twice() may be None (int | None)
# Two for clauses give one name two types: the filter binds n to an item of opts, which may be
# None, though the name's last type is int. CPython raises TypeError at twice(n)
from typing import Iterator


def twice(n: int) -> int:
    return n * 2


def run(n: int | None, opts: list[int | None], ints: list[int]) -> Iterator[int]:
    if n is None:
        return
    yield from ((n := i) for i in opts if (n := i) is None for i in ints)
    yield twice(n)


print(list(run(3, [None], [])))
