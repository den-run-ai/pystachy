# error: TypeVarTuple 'Ts' is no member of a union
# CPython raises TypeError building Ts | int, before it calls value(): a TypeVarTuple has no |
from typing import TypeVarTuple, cast

Ts = TypeVarTuple("Ts")


def value() -> int:
    print("called")
    return 1


print(cast(Ts | int, value()))
