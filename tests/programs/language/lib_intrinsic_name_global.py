# module functions named as lib's copy and enum intrinsics (__pys_copy_is_own,
# __pys_deepcopy_is_own, __pys_copy_is_object, __pys_enum_is) are those functions, at module
# level and in other functions: a call of one runs it, as in CPython, whichever branch its result
# takes
def __pys_copy_is_own(v: int) -> bool:
    print("own ran with", v)
    return v > 0


def __pys_deepcopy_is_own(v: int) -> bool:
    print("deep ran with", v)
    return v > 0


def __pys_copy_is_object(v: int) -> bool:
    print("object ran with", v)
    return v > 0


def __pys_enum_is(v: int, vs: list[int]) -> bool:
    print("member ran with", v, vs)
    return v in vs


def probe(x: int) -> None:
    print("own: true" if __pys_copy_is_own(x) else "own: false")
    print("deep: true" if __pys_deepcopy_is_own(x) else "deep: false")
    print("object: true" if __pys_copy_is_object(x) else "object: false")
    print("member: true" if __pys_enum_is(x, [3]) else "member: false")


if __pys_copy_is_own(-1):
    print("module own: true")
else:
    print("module own: false")
for x in [3, -3]:
    probe(x)
