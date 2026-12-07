# error: a dict[Key,int] cannot become an Any value: its items are typed, and Any's containers hold Any items (make it a dict[Any, Any] from the start, or copy it)
# pystachy: dynamic-any
# A new dict whose keys hash by their class's __hash__ is not boxed: inserting its keys again
# would call __hash__, which CPython's copy does not
from typing import Any


class Key:
    def __init__(self, n: int) -> None:
        self.n = n

    def __hash__(self) -> int:
        print("hash", self.n)
        return self.n

    def __eq__(self, o: object) -> bool:
        return isinstance(o, Key) and o.n == self.n


table = {Key(1): 1}
e: Any = table.copy()
print(len(e))
