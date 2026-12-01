# error: asdict() of an Any value is not supported: narrow it to its dataclass with isinstance() first (#486)
# pystachy: dynamic-any
# CPython copies the dataclass object an Any value holds; Pystachy needs its class to make the copy
import dataclasses
from dataclasses import dataclass
from typing import Any


@dataclass
class Point:
    x: int


p: Any = Point(1)
print(dataclasses.asdict(p))
