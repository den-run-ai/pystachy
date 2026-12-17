# pystachy: dynamic-any
from typing import Any
class Stack(list[int]):
    def push(self, v: int) -> None:
        self.append(v)
    def top(self) -> int:
        return self[-1]


sink: list[list[int]] = []


def widen() -> None:
    sink.append(Stack([9]))


widen()

xs = [[1], [2]]
xs.append(Stack([3]))
a: Any = xs
print(a, len(a), a[2], a[0] + [9], [3] in a)
b: Any = [[5], [6]]
b.append([7])
print(b, b[1][0], sorted(b, reverse=True))
