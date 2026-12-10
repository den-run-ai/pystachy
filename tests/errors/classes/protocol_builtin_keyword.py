# error: list[int] does not implement P.append() here: its parameter 'x' may be passed by keyword, which list[int].append() may not take by that name (declare the protocol's parameters positional-only, before /) (making the table of list[int] as P (for append), converted at tests/errors/classes/protocol_builtin_keyword.py:9)
from typing import Protocol


class P(Protocol):
    def append(self, x: int) -> None: ...


p: P = [1]
p.append(x=3)  # CPython: TypeError, list.append() takes no keyword arguments
print("appended")
