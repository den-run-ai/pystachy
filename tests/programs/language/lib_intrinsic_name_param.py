# parameters named as lib's copy and enum intrinsics (__pys_copy_is_own, __pys_deepcopy_is_own,
# __pys_copy_is_object, __pys_enum_is) are the callables passed in: a call of one runs it, as
# in CPython, whichever branch its result takes
from typing import Callable


def own(__pys_copy_is_own: Callable[[int], bool], x: int) -> str:
    return "own: true" if __pys_copy_is_own(x) else "own: false"


def deep(__pys_deepcopy_is_own: Callable[[int], bool], x: int) -> str:
    return "deep: true" if __pys_deepcopy_is_own(x) else "deep: false"


def obj(__pys_copy_is_object: Callable[[int], bool], x: int) -> str:
    return "object: true" if __pys_copy_is_object(x) else "object: false"


def member(__pys_enum_is: Callable[[int, list[int]], bool], x: int, xs: list[int]) -> str:
    return "member: true" if __pys_enum_is(x, xs) else "member: false"


def positive(v: int) -> bool:
    print("positive() ran with", v)
    return v > 0


def contains(v: int, vs: list[int]) -> bool:
    print("contains() ran with", v, vs)
    return v in vs


for x in [3, -3]:
    print(own(positive, x))
    print(deep(positive, x))
    print(obj(positive, x))
    print(member(contains, x, [3]))
