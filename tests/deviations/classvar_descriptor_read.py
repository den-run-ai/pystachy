# A ClassVar holding a builtin method descriptor that a call made (str.lower), read through an
# object of a class that is no str without calling it. CPython raises TypeError at the read, so
# it prints only "TypeError descriptor 'lower' for 'str' objects doesn't apply to a 'C' object";
# Pystachy raises the same TypeError when the method read is called, after its arguments, and so
# prints "read" first; see docs/language/compatibility.md ("Functions bound through a class
# attribute").
from typing import Callable, ClassVar


def choose() -> Callable[[str], str]:
    return str.lower


class C:
    low: ClassVar[Callable[[str], str]] = choose()


try:
    saved = C().low
    print("read")
    print(saved("ABC"))
except TypeError as e:
    print("TypeError", e)
