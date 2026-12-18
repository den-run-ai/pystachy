# error: typing.cast() to typing.TypeGuard[...] is only supported quoted
# A subscript of one of typing's names whose rules Pystachy does not check is not built unquoted: CPython may raise TypeError there, before it calls value()
from typing import TypeGuard, cast


def value() -> int:
    print("called")
    return 1


print(cast(TypeGuard[int], value()))
