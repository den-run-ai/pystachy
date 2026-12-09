# local functions named as lib's copy and enum intrinsics (__pys_copy_is_own,
# __pys_deepcopy_is_own, __pys_copy_is_object, __pys_enum_is) are those functions: a call of one
# runs it, as in CPython, whichever branch its result takes
def own(x: int) -> str:
    def __pys_copy_is_own(v: int) -> bool:
        print("own ran with", v)
        return v > 0

    return "own: true" if __pys_copy_is_own(x) else "own: false"


def deep(x: int) -> str:
    def __pys_deepcopy_is_own(v: int) -> bool:
        print("deep ran with", v)
        return v > 0

    return "deep: true" if __pys_deepcopy_is_own(x) else "deep: false"


def obj(x: int) -> str:
    def __pys_copy_is_object(v: int) -> bool:
        print("object ran with", v)
        return v > 0

    return "object: true" if __pys_copy_is_object(x) else "object: false"


def member(x: int, xs: list[int]) -> str:
    def __pys_enum_is(v: int, vs: list[int]) -> bool:
        print("member ran with", v, vs)
        return v in vs

    return "member: true" if __pys_enum_is(x, xs) else "member: false"


for x in [3, -3]:
    print(own(x))
    print(deep(x))
    print(obj(x))
    print(member(x, [3]))
