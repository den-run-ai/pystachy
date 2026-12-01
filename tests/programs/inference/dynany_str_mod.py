# pystachy: dynamic-any
# % of an Any str formats its right operand, as CPython's str.__mod__ does: the right operand's
# __rmod__ does not run, for an Any str as for a str known as such.
from typing import Any


class R:
    def __rmod__(self, other: str) -> str:
        return "R.__rmod__"

    def __str__(self) -> str:
        return "R()"


fmt: Any = "%s"
r: Any = R()
print("%s" % r)
print(fmt % r)
