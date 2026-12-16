# error: list[int] does not implement P.append() here: the builtin method cannot take every object for 'other'
from typing import Protocol


class P(Protocol):
    def append(self, other: object, /) -> None: ...


items = [1, 2]
p: P = items
p.append("x")  # CPython stores x. A list[int] cannot hold it.
print(items)
