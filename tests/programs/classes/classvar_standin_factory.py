# a factory returning a stand-in for a C function, a builtin or another: the value stored in a
# ClassVar does not bind when read through an instance (#2117)
import operator
from typing import Callable, ClassVar


def pick(name: str) -> Callable[[int, int], int]:
    if name == "+":
        return operator.add
    if name == "max":
        return max
    return operator.mul


class Plus:
    apply: ClassVar[Callable[[int, int], int]] = pick("+")


class Times:
    apply: ClassVar[Callable[[int, int], int]] = pick("*")


class Max:
    apply: ClassVar[Callable[[int, int], int]] = pick("max")


print(Plus.apply(6, 7), Times.apply(6, 7), Max.apply(6, 7))
print(Max().apply(6, 7))
print(Plus().apply(6, 7), Times().apply(6, 7))
