# A Stack stored through a Callable into a list that a call returned: every list[list[int]]
# holds Stack | list[int] items once a Stack is stored among list[int] items, whatever
# allocated it, so the call's result needs no provenance (#1804)
from typing import Callable


class Stack(list[int]):
    pass


def store(where: list[list[int]], value: Stack) -> None:
    where.append(value)


def allocate() -> list[list[int]]:
    return [[0]]


callback: Callable[[list[list[int]], Stack], None] = store
rows = allocate()
callback(rows, Stack([1]))
print(rows, type(rows[0]).__name__, type(rows[1]).__name__, isinstance(rows[1], Stack))
