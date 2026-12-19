# A subclass's ClassVar default naming a def whose first parameter takes the object, where the
# def comes after the class statement: the class statement reads the name before the def runs,
# so it raises NameError, as in CPython, though the class attribute's read through the class
# would raise NotImplementedError (#2073)
from typing import Callable, ClassVar


class G:
    f: ClassVar[Callable[[int], int]] = abs


print("before")


class H(G):
    f: ClassVar[Callable[[int], int]] = neg


def neg(first: G, *rest: int) -> int:
    return -len(rest)


print("after", H.f is not None)
