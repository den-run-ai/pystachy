# error: local_class_multirun_enum.py:7: error: a class inside a function is not supported: its base Enum, which is not one of the function's classes, object or a builtin
# an enum class, whose members lib's enum machinery keeps as objects of its own: rejected (CPython prints True False)
from enum import Enum


def size(n: int) -> bool:
    class Size(Enum):
        SMALL = 1
        LARGE = 2

    return (Size.SMALL if n < 10 else Size.LARGE) is Size.SMALL


print(size(1), size(20))
