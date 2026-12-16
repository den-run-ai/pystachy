# Documented deviation (docs/language/compatibility.md): CPython binds a function or lambda
# that a class attribute holds to the object reading it, as a method. Where Pystachy cannot
# compile that call (a lambda whose default the object would replace, whose body does not
# accept the object or which needs its own captured state), calling it through an object
# without a value of its own raises NotImplementedError. CPython calls add(obj), which raises
# TypeError (obj + 1), and get(obj), which returns -1. Through the class, or after an object
# assigns its own value, the call is CPython's.
from typing import Callable, ClassVar

def value() -> int:
    return 5


class C:
    add: ClassVar[Callable[[], int]] = lambda i=3: i + 1
    get: ClassVar[Callable[[], int]] = value


def install(k: int) -> None:
    C.get = lambda d=None: k if d is None else -1


install(2)
c = C()
c.add = value
c.get = value
print(C.add(), C.get(), c.add(), c.get())
try:
    print(C().add())
except NotImplementedError as e:
    print("NotImplementedError:", e)
except TypeError:
    print("TypeError")
try:
    print(C().get())
except NotImplementedError as e:
    print("NotImplementedError:", e)
