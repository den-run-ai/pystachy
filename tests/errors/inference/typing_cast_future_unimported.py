# error: name 'List' is not defined where typing.cast() reads it
# from __future__ import annotations defers annotations, not a call's argument: CPython raises
# NameError reading List, before it calls value()
from __future__ import annotations

from typing import cast


def value() -> int:
    print("called")
    return 1


print(cast(List[int], value()))
