# error: unsupported type annotation
# pystachy: dynamic-any
# collections.abc's Set is an interface, no builtin set: bare, it is not the set of Any items that
# a bare set or typing.Set is in this module (tests/programs/inference/dynany_bare_containers.py).
from collections.abc import Set


def size(items: Set) -> int:
    return len(items)


print(size({1, 2}))
