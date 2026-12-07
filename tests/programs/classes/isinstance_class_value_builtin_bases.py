# isinstance() with a builtin class held in a list of classes finds the builtin class that an
# object's class derives from: a list's of a class deriving from list[int], a dict's of one
# deriving from dict, an int's of an IntEnum or IntFlag member, a str's of a StrEnum member
from enum import IntEnum, IntFlag, StrEnum


class Numbers(list[int]):
    pass


class Counts(dict[str, int]):
    pass


class Color(IntEnum):
    RED = 1


class Perm(IntFlag):
    READ = 4


class Mode(StrEnum):
    FAST = "fast"


kinds = [list, dict, int, str, object, tuple]
print([isinstance(Numbers([1, 2]), k) for k in kinds])
print([isinstance(Counts(a=1), k) for k in kinds])
print([isinstance(Color.RED, k) for k in kinds])
print([isinstance(Perm.READ, k) for k in kinds])
print([isinstance(Mode.FAST, k) for k in kinds])
