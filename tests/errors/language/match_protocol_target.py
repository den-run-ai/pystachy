# error: a Protocol cannot be the class of a class pattern
# CPython raises TypeError when a class pattern needs isinstance() with this Protocol.
from typing import Protocol


class HasValue(Protocol):
    def value(self) -> int: ...


class C:
    def value(self) -> int:
        return 42


match C():
    case HasValue():
        print("matched")
