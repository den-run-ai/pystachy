# error: class attribute 'getv' of 'D' holds a method of its base dict (getv = dict.get): reading it through an object is not supported (CPython binds the object to the method, as for a method defined with def); call the method itself (x.get(...))
from typing import Callable, ClassVar


class D(dict[str, int]):
    getv: ClassVar[Callable[[dict[str, int], str], int | None]] = dict.get


d = D()
d["a"] = 1
print(d.getv("a"))
