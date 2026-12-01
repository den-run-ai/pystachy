# pystachy: dynamic-any
# A class pattern nested in another matches the Any value of the outer object's field
from dataclasses import dataclass
from typing import Any


@dataclass
class Box:
    value: int


@dataclass
class Outer:
    value: Any


def classify(value: Outer) -> int:
    match value:
        case Outer(Box(item)):
            return item
        case _:
            return -1


print(classify(Outer(Box(7))))
