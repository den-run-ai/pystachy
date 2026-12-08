# Containers whose items are typed by a base enum class (Enum, ReprEnum), or by two int-like or two
# str-like enum classes, compare their items as CPython does where the program has IntEnum or
# StrEnum members: two of those compare by their int or str payloads, which the compiler checked
# as a method of the class and crashed on (KeyError: '@scalar')
from enum import Enum, IntEnum, IntFlag, ReprEnum, StrEnum


class Shade(Enum):
    DARK = 1


class Num(IntEnum):
    ONE = 1
    TWO = 2


class Cnt(IntEnum):
    ONE = 1
    THREE = 3


class Bits(IntFlag):
    A = 1
    B = 2


class Tag(StrEnum):
    A = "a"


class Key(StrEnum):
    A = "a"


d: dict[str, Enum] = {"a": Shade.DARK}
e: dict[str, Enum] = {"a": Shade.DARK, "b": Num.ONE}
print(d == e, d != e, d == {"a": Shade.DARK}, e == {"a": Shade.DARK, "b": Num.ONE})
items: list[Enum] = [Shade.DARK, Num.ONE, Tag.A]
print(items == [Shade.DARK, Num.ONE, Tag.A], Num.ONE in items, Num.TWO in items, Tag.A in items)
print(items.count(Num.ONE), items.index(Tag.A), items != [Shade.DARK, Num.TWO, Tag.A])
nums: list[ReprEnum] = [Num.TWO, Num.ONE]
print(sorted(nums), nums == [Num.TWO, Num.ONE], nums < [Num.TWO, Num.TWO], max(nums), min(nums))
pair: tuple[Enum, Enum] = (Num.ONE, Tag.A)
print(pair == (Num.ONE, Tag.A), pair != (Num.TWO, Tag.A))
# (and lists of two int-like or two str-like enum classes: payloads again)
a: list[Num] = [Num.ONE, Num.TWO]
b: list[Cnt] = [Cnt.ONE, Cnt.THREE]
f: list[Bits] = [Bits.A, Bits.B]
print(a == b, a != b, b == a, a == f, f != a, nums == a, a == nums)
t: list[Tag] = [Tag.A]
k: list[Key] = [Key.A]
print(t == k, k != t, items[2:] == t, t == items[2:])
d1: dict[str, Num] = {"a": Num.ONE}
d2: dict[str, Cnt] = {"a": Cnt.ONE}
print(d1 == d2, d2 != d1, (Num.ONE,) == (Cnt.ONE,))
