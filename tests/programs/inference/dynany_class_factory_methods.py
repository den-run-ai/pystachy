# pystachy: dynamic-any
# A class with methods, used only as a factory through Any, is constructed as CPython does: its
# initializer is prepared in a whole-program trial (#2252).
from typing import Any


class Record:
    def __init__(self, value: int) -> None:
        self.value = value

    def read(self) -> int:
        return self.value


factory: Any = Record
try:
    print(factory(7).value)
except NotImplementedError as exc:
    print(str(exc))
