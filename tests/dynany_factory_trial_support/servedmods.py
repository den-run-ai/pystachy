from typing import Any


class P:
    def __init__(self, x: int) -> None:
        self.x = x

    def m(self) -> int:
        return self.x * 10


def make() -> P:
    return P(5)


class R:
    def __init__(self) -> None:
        self.n = 1

    def build(self) -> Any:
        return make()
