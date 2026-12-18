# error: name 'Any' is not defined where typing.cast() reads it
# CPython raises NameError reading Any, which nothing imports, before it calls value()
from __future__ import annotations

from typing import cast


def value() -> int:
    print("called")
    return 1


print(cast(int | Any, value()))
