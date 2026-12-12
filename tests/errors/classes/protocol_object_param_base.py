# error: C does not implement P.append() here: the callable for 'append' cannot take every object for 'other'
from typing import Protocol


class P(Protocol):
    def append(self, other: object, /) -> None: ...


class C(list[int]):
    pass


items = C([1, 2])
p: P = items
p.append("x")  # Inherited list.append also requires the item type to match.
print(items)
