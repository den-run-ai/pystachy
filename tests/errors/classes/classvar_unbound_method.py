# error: class attribute 'low' of 'C' holds an unbound method (low = str.lower): reading it through an object is not supported (CPython raises TypeError, as the method does not apply to a 'C' object); read it through the class (C.low)
from typing import Callable, ClassVar


class C:
    low: ClassVar[Callable[[str], str]] = str.lower


print(C.low("AB"))
print(C().low("AB"))
