# error: Stack does not implement P.pop() here: its parameter 'i' has a default value, which a call that leaves it out would pass to list.pop(), a base class's method, where CPython passes nothing and the callee takes its own default (making the table of Stack as P (for pop), converted at tests/errors/classes/protocol_builtin_base.py:16)
from typing import Protocol


class P(Protocol):
    def pop(self, i: int = 0, /) -> int: ...


class Stack(list[int]):
    pass


s = Stack()
s.append(1)
s.append(2)
p: P = s
print(p.pop())  # CPython: 2, list.pop's own default (-1)
