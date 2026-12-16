# A positional-only callable supplied by a field or hook may accept object.
# The argument in the second position uses the same storage as the protocol.
from typing import Callable, Protocol


class P(Protocol):
    def label(self, first: int, value: object, /) -> str: ...


def label(first: int, value: object) -> str:
    return str(first) + ":" + repr(value)


class Field:
    def __init__(self) -> None:
        self.label: Callable[[int, object], str] = label


class Hook:
    def __getattr__(self, name: str) -> Callable[[int, object], str]:
        print(name)
        return label


ps: list[P] = [Field(), Hook()]
for p in ps:
    print(p.label(1, "a"), p.label(2, None))


class Append(Protocol):
    def append(self, item: object, /) -> None: ...


items: list[object] = [1]
a: Append = items
a.append("tea")
a.append(None)
print(items)


class Has(Protocol):
    def __contains__(self, item: object) -> bool: ...


containers: list[Has] = [[1, 2], (1, 2), {1, 2}, {1: "yes"}, items]
for c in containers:
    print(1 in c, "tea" in c, None in c)
