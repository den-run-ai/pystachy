# pystachy: dynamic-any
from typing import Any


class C4:
    def __init__(self, x: int) -> None:
        self.x = x

    def m(self) -> int:
        return self.x + 40


class C3:
    def __init__(self, x: int) -> None:
        self.x = x
        k: Any = C4
        self.k: Any = k

    def m(self) -> int:
        return self.x + 30


class C2:
    def __init__(self, x: int) -> None:
        self.x = x
        k: Any = C3
        self.k: Any = k

    def m(self) -> int:
        return self.x + 20


class C1:
    def __init__(self, x: int) -> None:
        self.x = x
        k: Any = C2
        self.k: Any = k

    def m(self) -> int:
        return self.x + 10
