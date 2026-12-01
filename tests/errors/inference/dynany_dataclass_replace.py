# error: replace() of an Any value is not supported: narrow it to its dataclass with isinstance() first (#486)
# pystachy: dynamic-any
import dataclasses
from dataclasses import dataclass
from typing import Any


@dataclass
class Point:
    x: int


p: Any = Point(1)
print(dataclasses.replace(p, x=2))
