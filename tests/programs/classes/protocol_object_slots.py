# Implicit comparisons and hashing use the implementation's object slots.
# A discarded attribute read also finds those methods before __getattr__.
from typing import Protocol


class P(Protocol):
    def __eq__(self, other: object) -> bool: ...
    def __ne__(self, other: object) -> bool: ...
    def __hash__(self) -> int: ...


class Hook:
    def __getattr__(self, name: str) -> int:
        print("hook", name)
        return 1


def check(p: P, other: P, raw: Hook) -> None:
    eq = p.__eq__
    ne = p.__ne__
    h = p.__hash__
    print(p == p, p != p, p == other, p != other)
    print(hash(p) == hash(raw))


value = Hook()
check(value, Hook(), value)
