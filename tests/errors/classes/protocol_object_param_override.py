# error: D.same() does not implement P.same() here: its parameter 'other' is annotated int, and a call through the protocol may pass any value, as the protocol's parameter 'other' is annotated object (annotate both alike) (making the table of C as P (for same), converted at tests/errors/classes/protocol_object_param_override.py:19)
from typing import Protocol


class P(Protocol):
    def same(self, other: object) -> bool: ...


class C:
    def same(self, other: object) -> bool:
        return other is self


class D(C):
    def same(self, other: int) -> bool:
        return other == 1


p: P = C()
# CPython: False. A subclass of an implementation is one too: a C value may be a D, whose
# parameter annotated int would take only an int from the table's entry
print(p.same("a"))
