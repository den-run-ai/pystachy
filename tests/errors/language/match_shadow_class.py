# error: class patterns require a statically known dataclass, or a class without a base, subclasses or attribute hooks whose __match_args__, if any, is a tuple of attribute names
from dataclasses import dataclass


@dataclass
class Point:
    x: int


def choose(Point: int, value: int) -> int:
    match value:
        case Point():
            return 1
    return 0


print(choose(1, 2))
