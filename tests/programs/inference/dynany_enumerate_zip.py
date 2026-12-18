# pystachy: dynamic-any
# enumerate(zip(...)) in a for loop over Any values: each round takes the next item of each
from typing import Any


def pairs(xs: Any, ys: Any, first: Any) -> None:
    for i, (x, y) in enumerate(zip(xs, ys), first):
        print(i, x, y)


class Rows:
    def __init__(self) -> None:
        self.left: Any = [1, "two", 3.5]
        self.right: Any = {"a": 1, "b": 2}

    def show(self) -> None:
        for i, (x, k) in enumerate(zip(self.left, self.right)):
            print(i, x, k, self.right[k])
        for i, item in enumerate(zip(self.left, [10, 20])):
            print(i, item)


pairs([1, 2, 3], "ab", 1)
pairs((1.5, None), [[1], {2: 3}], True)
Rows().show()
box: Any = [4, 5]
print([(i, a + b) for i, (a, b) in enumerate(zip(box, [1, 1]), 2)])
try:
    pairs([1], 5, 0)
except TypeError as ex:
    print("TypeError", ex)
try:
    pairs([1], [2], "s")
except TypeError as ex:
    print("TypeError", ex)
