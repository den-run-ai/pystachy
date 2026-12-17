# A closure that a ClassVar holds and that cannot take the object (*args: int) raises
# NotImplementedError when called through an object, where CPython binds it and passes the
# object; see docs/language/compatibility.md ("Functions bound through a class attribute").
# Each read still keeps its own closure: tests/programs/classes/classvar_closure_bind_identity.py.
from typing import Callable, ClassVar


def make(n: int) -> Callable[[int], int]:
    def inner(*args: int) -> int:
        return n + len(args)
    return inner


class C:
    go: ClassVar[Callable[[int], int]] = abs


C.go = make(10)
c = C()
first = c.go
C.go = make(20)
print(first == c.go, C.go(1))
try:
    print(first(1))
except NotImplementedError as e:
    print("NotImplementedError", str(e)[str(e).find("> bound") + 2 :])  # (the closure's name holds its file)
