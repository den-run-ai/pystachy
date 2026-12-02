# pystachy: dynamic-any
# type() of a builtin iterator of an Any value is a class object, the same for two iterators of one value:
# a str's (a non-ASCII one too), a list's, a tuple's, a dict's, a set's and a frozenset's, and
# reversed() of a sequence
from typing import Any

xs: list[Any] = ["ab", "hé", [1], (2,), {3: 4}, {5}, frozenset({6})]
for x in xs:
    a = iter(x)
    b = iter(x)
    t = type(a)  # (the class object itself)
    print(t is type(b), isinstance(t, type), t.__name__ == type(b).__name__)
for x in xs[:5]:
    print(type(reversed(x)) is type(reversed(x)))
