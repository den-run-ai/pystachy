# Deliberately no dynamic-any directive (see dynany_identity_scope_generators.py): here the
# generators are in a field of an object in another object's field, and in an optional field.
from typing import Iterator, Optional
import genlib


def count(n: int) -> Iterator[int]:
    for i in range(n):
        yield i * 1000 + 7


class Holder:
    def __init__(self, it: Iterator[int]) -> None:
        self.it = it


class Outer:
    def __init__(self, inner: Holder, opt: Optional[Iterator[int]]) -> None:
        self.inner = inner
        self.opt = opt


print(genlib.nested(Outer(Holder(count(3)), count(2))))
