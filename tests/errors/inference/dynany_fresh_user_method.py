# error: a list[str] cannot become an Any value: its items are typed, and Any's containers hold Any items (make it a list[Any] from the start, or copy it)
# pystachy: dynamic-any
# A method of the program's class named like a builtin one may return a list that a field
# still holds: only the builtin's new list becomes an Any value's boxes
from typing import Any


class Words:
    def __init__(self) -> None:
        self.parts = ["p", "q"]

    def split(self) -> list[str]:
        return self.parts


w = Words()
e: Any = w.split()
e.append("r")
print(w.parts)
