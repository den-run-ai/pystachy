from typing import Callable, ClassVar


def helper(self: "Shape", k: int) -> int:
    return self.size * k


class Shape:
    scale: ClassVar[Callable[["Shape", int], int]] = helper

    def __init__(self, size: int) -> None:
        self.size = size

    def run(self) -> int:
        return self.scale(3)


class Big(Shape):
    pass


print(Shape(2).run(), Big(5).run(), Shape.scale(Shape(4), 2), Big(1).scale(7))
