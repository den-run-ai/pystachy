from typing import Any


class Broken:
    def __init__(self, x: int) -> None:
        self.x = x

    def __str__(self) -> str:
        return "Q" + self.x  # type: ignore

    def __sub__(self, o: "Broken") -> "Broken":
        return Broken(self.x - o.nope)  # type: ignore


class Subtract:
    @staticmethod
    def sub(a: Any, b: Any) -> Any:
        return a - b
