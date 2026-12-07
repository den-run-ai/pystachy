# Deliberately no dynamic-any directive (see dynany_identity_scope_generators.py): here the
# generator is in a field of a subclass of the class that another object's field is annotated with.
from typing import Iterator
import genlib


def count(n: int) -> Iterator[int]:
    for i in range(n):
        yield i * 1000 + 7


class Base:
    def __init__(self) -> None:
        self.n = 1


class WithGen(Base):
    def __init__(self, n: int) -> None:
        super().__init__()
        self.it = count(n)


class Keeper:
    def __init__(self, base: Base) -> None:
        self.base = base


w = WithGen(4)
print(genlib.held(Keeper(w)), w.n)
