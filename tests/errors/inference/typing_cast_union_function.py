# error: typing.cast is no type
# CPython raises TypeError building cast | int, before it calls value(): a function is no member of a union
from typing import cast


def value() -> int:
    print("called")
    return 1


print(cast(cast | int, value()))
