# error: an object of Tags, a class that derives from set, as an Any value is not supported yet
# pystachy: dynamic-any
from typing import Any


class Tags(set[str]):
    pass


x: Any = Tags(["a"])
print(x)
