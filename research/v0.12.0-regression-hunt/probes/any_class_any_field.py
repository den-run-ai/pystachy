# pystachy: dynamic-any
from typing import Any

class Box:
    def __init__(self, v: Any) -> None:
        self.v = v
b = Box([1, 2])
b.v.append(3)
c = Box(b.v)
c.v.append(4)
print(b.v, c.v, b.v is c.v)
b.v = "str"
print(b.v, c.v)
bs = [Box(1), Box("a"), Box(None)]
print([x.v for x in bs])
