# pystachy: dynamic-any
# A class-body alias of a method, called through a dynamic Any receiver and getattr().
from typing import Any


class V:
    def __init__(self, x: float) -> None:
        self.x = x

    def __mul__(self, k: float) -> "V":
        return V(self.x * k)

    __rmul__ = __mul__

    def name(self) -> str:
        return "v"

    label = name


def use(o: Any) -> Any:
    return (2.0 * o).x, o.label(), getattr(o, "label")()


print(use(V(1.5)))
