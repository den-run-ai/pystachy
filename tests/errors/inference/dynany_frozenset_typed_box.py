# error: a frozenset[str] cannot become an Any value: its elements are typed, and Any's sets hold Any elements (make it a frozenset[Any] from the start, or copy it)
# pystachy: dynamic-any
# nor can a frozenset of typed elements (#775; CPython prints 2)
from typing import Any


def size(x: Any) -> int:
    return len(x)


names = frozenset(["a", "b"])
print(size(names))
