# pystachy: dynamic-any
# Generators of the program's functions named as lib's itertools' are generators: their type(),
# and close() through Any of one that returns a value as it closes, where itertools' own islice
# of the same item type is compiled too
from itertools import islice as take
from typing import Any


def islice():
    yield 1


def _islice():
    try:
        yield 1
    except GeneratorExit:
        return "closed"


print(list(take([1, 2, 3], 2)))
print(type(islice()).__name__, type(_islice()).__name__, type(islice()) is type(take([1], 1)))
b: Any = _islice()
print(next(b))
print(b.close())
c: Any = take([4, 5], 1)
print(type(c).__name__, type(c) is type(b))
