# pystachy: dynamic-any
# A class pattern of an Any subject tests isinstance() and binds the object's fields
from dataclasses import dataclass
from typing import Any


@dataclass
class Box:
    value: int


def classify(value: Any) -> int:
    match value:
        case Box(item):
            return item
        case _:
            return -1


print(classify(Box(7)))
