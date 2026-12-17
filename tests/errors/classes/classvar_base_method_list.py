# error: class attribute 'ap' of 'L' holds a method of its base list (ap = list.append): reading it through an object is not supported (CPython binds the object to the method, as for a method defined with def); call the method itself (x.append(...))
from typing import Callable, ClassVar


class L(list[int]):
    ap: ClassVar[Callable[[list[int], int], None]] = list.append


l = L()
l.append(2)
l.ap(1)
print(l)
