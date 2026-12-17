from typing import Protocol


class Value(Protocol):
    def get(self) -> int: ...


class Box:
    def __init__(self, x: int) -> None:
        self.x = x

    def get(self) -> int:
        return self.x


def show(v: Value) -> None:
    match v:
        case Box(x=n):
            print(n)
        case _:
            print("other")


show(Box(42))
