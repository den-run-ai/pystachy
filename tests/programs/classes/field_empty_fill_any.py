# pystachy: dynamic-any
# A field given [] or {} whose first fill is an Any container holds it boxed, as the type its
# first fill shows (list[Any] items of a list[dyn]): reads of the items see the values (#118)
from typing import Any


class Bag:
    def __init__(self) -> None:
        self.items = []
        self.d = {}


b = Bag()
x: list[Any] = [1, "x"]
b.items.append(x)
print(b.items[0][0], b.items[0][1])
b.d["k"] = x
print(b.d["k"][1], len(b.d))
