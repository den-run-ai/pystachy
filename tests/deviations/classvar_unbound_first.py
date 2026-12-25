# A subclass's ClassVar function whose first parameter takes the object (first: "G") but not
# the Callable's first argument binds where it is read through an object
# (tests/programs/classes/classvar_bind_first_rest.py). Called through the class, it raises
# NotImplementedError; CPython calls it unbound, passing -3 as first, and prints 10. See
# docs/language/compatibility.md ("Functions bound through a class attribute").
from typing import Callable, ClassVar


class G:
    f: ClassVar[Callable[[int], int]] = abs


def neg(first: "G", *rest: int) -> int:
    return len(rest) + 10


class H(G):
    f: ClassVar[Callable[[int], int]] = neg


print(H().f(-3), G.f(-3))
try:
    print(H.f(-3))
except NotImplementedError as e:
    print("NotImplementedError", e)
