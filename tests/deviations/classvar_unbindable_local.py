# A subclass's ClassVar function that cannot take the object (*args: int) raises
# NotImplementedError when called through a base-class read of the subclass's object, also
# where the function that made the object has a parameter named NotImplementedError, which
# the raise does not read; CPython binds the function and passes the object. See
# docs/language/compatibility.md ("Functions bound through a class attribute").
from typing import Callable, ClassVar


def count(*args: int) -> int:
    return len(args)


class Base:
    go: ClassVar[Callable[[int], int]] = abs


class Child(Base):
    go: ClassVar[Callable[[int], int]] = count


def construct(NotImplementedError: int) -> Child:
    return Child()


def call(b: Base) -> int:
    return b.go(7)


print(call(Base()), Child.go(7))
try:
    print(call(construct(0)))
except NotImplementedError as e:
    print("NotImplementedError", e)
