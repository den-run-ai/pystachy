# error: class attribute 'low' of 'C' holds a function (low = ...): reading it through an object is not supported (CPython binds the object to the function's first parameter, as for a method); read it through the class (C.low), or define low with def
from typing import Callable, ClassVar


class C:
    low: ClassVar[Callable[[str], str]] = str.lower


print(C.low("AB"))
print(C().low("AB"))
