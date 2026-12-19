# error: name 'List' is not defined where typing.cast() reads it
# CPython raises NameError reading List, an argument of the program's generic class, before it
# calls value()
from __future__ import annotations

from typing import Generic, TypeVar, cast

T = TypeVar("T")


class G(Generic[T]):
    pass


def value() -> int:
    print("called")
    return 1


print(cast(G[List[int]], value()))
