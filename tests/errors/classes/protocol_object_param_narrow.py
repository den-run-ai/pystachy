# error: C.take() does not implement P.take() here: its parameter 'other' is annotated int, and a call through the protocol may pass any value, as the protocol's parameter 'other' is annotated object (annotate both alike) (making the table of C as P (for take), converted at tests/errors/classes/protocol_object_param_narrow.py:14)
from typing import Protocol


class P(Protocol):
    def take(self, other: object) -> str: ...


class C:
    def take(self, other: int) -> str:
        return "int " + str(other)


p: P = C()
# CPython: int 1, then int a: it passes "a" to a parameter annotated int unchecked, which a
# table entry taking an int would convert, raising a TypeError CPython does not
print(p.take(1))
print(p.take("a"))
