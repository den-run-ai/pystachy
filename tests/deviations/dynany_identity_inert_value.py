# pystachy: dynamic-any
# A number crosses an identity-inert module's boundary by value: each call result and
# each read of its variables and fields is a new number here, where CPython's names,
# attributes and arguments hold one object. Its value is CPython's. A variable of this
# module that takes such a number holds one object from then on.
from typing import Any
from devmods import identity_inert_values as inert


def same(a: Any, b: Any) -> bool:
    return a is b


number = int("70000")
nan = float("nan")
cursor = inert.Cursor("x" * 1000)
print(cursor.pos, cursor.seek(number), inert.same(1.5), inert.mixed(number), inert.LIMIT)
print("field read twice", same(cursor.pos, cursor.pos))
print("argument and field", same(cursor.pos, number))
print("argument and result", same(inert.same(nan), nan), same(inert.mixed(number), number))
cursor.mark = number
print("stored field", same(cursor.mark, number))
inert.LIMIT = number
print("stored variable", same(inert.LIMIT, number), same(inert.LIMIT, inert.LIMIT))
kept: list[Any] = [inert.RATE]
print("NaN search", inert.RATE in kept)
local = inert.same(nan)
print("one object once bound here", same(local, local), local in [local])
