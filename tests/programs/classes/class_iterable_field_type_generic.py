# A class whose only Iterable field is annotated with a generic type statement's alias
# (type Seq[T] = Iterable[T]): the field is a stored interface (#1404)
from typing import Iterable

type Seq[T] = Iterable[T]


class Total:
    items: Seq[int]

    def __init__(self, items: Seq[int]) -> None:
        self.items = items

    def total(self) -> int:
        return sum(self.items)


print(Total([1, 2]).total())
print(Total((3, 4)).total())
print(Total(range(5)).total())
