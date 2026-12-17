# Documented deviation (docs/dynamic-any.md#numeric-identity-gaps): divmod() of typed ints is a
# fixed typed tuple, whose numeric items lose their objects, so its remainder is a new object where
# CPython's is x itself (x % m keeps it: dynany_identity_mod.py; Any operands keep it too:
# dynany_identity_mod_any.py). CPython prints True for each identity below.
# pystachy: dynamic-any
from typing import Any


def split(x: int, m: int) -> None:
    a: Any = divmod(x, m)[1]
    b: Any = x
    q, r = divmod(x, m)
    c: Any = r
    print(a is b, c is b, a == b, q)


split(int("10000000000"), 1 << 50)
