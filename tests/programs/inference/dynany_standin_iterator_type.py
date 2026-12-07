# pystachy: dynamic-any
# lib/ makes itertools' iterators, a bytearray's and a MappingProxyType's as generators: type() of
# one, typed or held in Any, is the type CPython gives it (islice, bytearray_iterator, ...), not
# generator: its names, a comparison with another generator's or a builtin type, and isinstance()
import types
from itertools import accumulate, chain, count, groupby, islice, product, repeat, zip_longest
from typing import Any


def g():
    yield "x"


it = islice("abc", 2)
held: Any = chain([1], [2])
maybe = None
maybe = count()
ba = bytearray(b"ab")
mp = types.MappingProxyType({"k": 1})
print(type(it).__name__, type(it).__qualname__, type(it).__module__)
print(type(it) is type(islice("xy", 1)), type(it) is type(g()), type(it) is list, type(it) == type(held))
print(type(held), type(held).__name__, type(held).__qualname__, type(held).__module__)
print(type(held) is type(chain()), type(held) is type(g()), type(held) is dict)
print(type(maybe).__name__, type(maybe))
print(type(iter(ba)).__name__, type(iter(mp)).__name__, type(mp.__reversed__()).__name__)
print(type(iter(mp)) is type(iter({"a": 2})))
print(type(chain()).__name__, type(zip_longest()).__name__, type(repeat(1, 2)).__name__, type(product()).__name__)
print(type(count(True)).__name__, type(count(1.5)).__name__, type(accumulate([True])).__name__)
k, grp = next(groupby("aab"))
print(type(grp).__name__, type(grp).__module__)
print(type(g()).__name__, type(g()) is type(g()))
a: Any = g()
print(type(a).__name__, type(a) is type(it), type(a) is type(g()))
print(isinstance(it, type(it)), isinstance(it, type(g())))
print(list(it), next(held), next(maybe), list(iter(ba)), list(iter(mp)))
