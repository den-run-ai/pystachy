# pystachy: dynamic-any
# A sentinel parameter that its function gives an Any value cannot take the sentinel as an object
# (object_sentinel_items_dynamic.py): that function takes the dynamic value, and its test p is S runs
# at run time, while another function of the module still decides it.
from typing import Any, Final

_dummy: Final[Any] = object()


def size(x: list[int] = _dummy) -> int:
    if x is _dummy:
        y: Any = [5]
        x = y
    return len(x)


def pick(x: list[int] = _dummy, other: list[int] = _dummy) -> list[int]:
    return x if x is not _dummy else other if other is not _dummy else []


def same(x: list[int] = _dummy) -> bool:
    w: Any = _dummy
    return x is w


print(size(), size([1, 2]), size(_dummy))
print(pick(), pick([1]), pick(other=[2]), pick(_dummy, [3]))
print(same(), same([1]), same(_dummy))
