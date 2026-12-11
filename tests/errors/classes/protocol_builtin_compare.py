# error: str does not implement P.__eq__() here: str.__eq__() returns NotImplemented for an argument of another type, which a str | None may be, where this entry would give =='s result (annotate the parameter with the implementation's type, or compare with ==) (making the table of str as P (for __eq__), converted at tests/errors/classes/protocol_builtin_compare.py:13)
from typing import Protocol


class P(Protocol):
    def __eq__(self, other: str | None, /) -> bool: ...


def check(p: P) -> None:
    print(p.__eq__(None))  # CPython: NotImplemented


check("x")
