# error: unpacking a Any into the arguments of __main__.Point() is not supported (a tuple's items are)
# pystachy: dynamic-any
# A class's constructor takes an Any pack only where a static call prepared its initializer,
# which this call cannot know: it stays a compile-time rejection, not a run-time one
from typing import Any


class Point:
    def __init__(self, x: int, y: int) -> None:
        self.x = x
        self.y = y


row: Any = (1, 2)
p = Point(*row)
print(p.x, p.y)
