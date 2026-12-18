# error: hash() of Pair | Plain is not supported
from typing import NamedTuple


class Pair(NamedTuple):
    a: int


class Plain:
    pass


def f(v: Pair | Plain) -> int:
    return hash(v)


print(f(Pair(1)) == hash((1,)))
