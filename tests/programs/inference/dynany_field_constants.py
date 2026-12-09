# pystachy: dynamic-any
# In a module that opts in to dynamic Any, a field or class attribute stored from a module
# constant takes the type that constant's value has here, as in a module that does not opt in:
# scalars, a tuple, a list, an object, and values that are Any values (a call declared to
# return Any, an item of a list of them, a JSON document), which type the field as Any
import json
from typing import Any

WIDTH = 8
RATIO = 2.5
NAME = "units"
LOW = -3
PAIR = (1, "a")
SIZES = [1, 2]


class Point:
    def __init__(self, x: int) -> None:
        self.x = x


ORIGIN = Point(0)


def config() -> Any:
    return {"depth": 2}


CONFIG = config()
ITEMS: list[Any] = [7, "seven"]
FIRST = ITEMS[0]
DOC = json.loads('{"k": [1, 2]}')


class Shape:
    width = WIDTH
    label = NAME

    def __init__(self, scale: int) -> None:
        self.width = WIDTH * scale
        self.ratio = RATIO
        self.name = NAME
        self.low = LOW
        self.pair = PAIR
        self.sizes = SIZES
        self.origin = ORIGIN
        self.config = CONFIG
        self.first = FIRST
        self.doc = DOC


s = Shape(3)
print(Shape.width, Shape.label, s.width, s.ratio, s.name, s.low, s.pair, s.sizes, s.origin.x)
print(s.config, s.first, s.doc)
s.sizes.append(3)
print(SIZES, s.sizes is SIZES)
s.config = "replaced"
s.first = [s.first]
s.doc["k"].append(3)
print(s.config, s.first, DOC)
Shape.width = WIDTH + 1
print(Shape.width, Shape(1).width)
