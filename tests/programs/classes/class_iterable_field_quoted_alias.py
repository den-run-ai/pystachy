# A field whose annotation is a string that names Iterable by an import's alias ("It[int]",
# from typing import Iterable as It), in a program that names Iterable nowhere else: the field
# is a stored interface, and its table's iter() needs the iterators module loaded
from typing import Iterable as It


class C:
    xs: "It[int]"

    def __init__(self) -> None:
        self.xs = [1]

    def use(self, ys: "It[int]") -> None:
        self.xs = ys


c = C()
print(list(c.xs))
c.use((2, 3))
print(list(c.xs))
c.use(range(4, 6))
print(sum(c.xs))
