# error: typing.Optional is no type argument
# CPython raises TypeError building Optional | int, before it calls value()
from typing import Optional, cast


def value() -> int:
    print("called")
    return 1


print(cast(Optional | int, value()))
