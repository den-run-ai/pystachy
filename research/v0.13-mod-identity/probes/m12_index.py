# pystachy: dynamic-any
from typing import Any


class Index:
    def __init__(self, x: int) -> None:
        self.x = x

    def __index__(self) -> int:
        return self.x


x = int("1000")
original: Any = x
arg: Any = Index(x)
print(range(arg).stop is original)
