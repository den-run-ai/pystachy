# A ClassVar holding a builtin method descriptor that a factory returns (str.lower), called
# through an object of a class that is not a str: CPython raises TypeError once the arguments
# are evaluated, naming the object's class, also for a subclass's object read through the
# base; the read through the class calls the method (#2116).
from typing import Callable, ClassVar


def choose(upper: bool) -> Callable[[str], str]:
    return str.upper if upper else str.lower


def arg(s: str) -> str:
    print("arg", s)
    return s


class C:
    low: ClassVar[Callable[[str], str]] = choose(False)


class D(C):
    pass


class E(C):
    low: ClassVar[Callable[[str], str]] = choose(True)


def call(c: C, s: str) -> str:
    return c.low(arg(s))


print(C.low("ABC"), D.low("DEF"), E.low("ghi"))
for c in [C(), D(), E()]:
    try:
        print(call(c, "XyZ"))
    except TypeError as e:
        print("TypeError", e)
try:
    print(D().low(arg("Q")))
except TypeError as e:
    print("TypeError", e)
