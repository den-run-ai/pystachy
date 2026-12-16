# pystachy: python-int
# x in ys where x is a promoting int: one past 64 bits is no item of a container of 64-bit ints
# (a range, a list of bools, a tuple of runtime length), and lists, sets and dict keys of ints
# compare it exactly. A container that may be None is shown not None first
def in_list(ys: list[int], x: int) -> bool:
    return x in ys


def in_set(ys: set[int], x: int) -> bool:
    return x in ys


def in_dict(ys: dict[int, str], x: int) -> bool:
    return x not in ys


def in_bools(ys: list[bool], x: int) -> bool:
    return x in ys


def in_range(r: range, x: int) -> bool:
    return x in r


def in_tuple(ys: tuple[int, ...], x: int) -> bool:
    return x not in ys


def in_pair(ys: tuple[int, int], x: int) -> bool:
    return x in ys


def maybe_range(r: range | None, x: int) -> bool:
    return x in r


def maybe_list(ys: list[int] | None, x: int) -> bool:
    return x in ys


def maybe_bools(ys: list[bool] | None, x: int) -> bool:
    return x not in ys


def maybe_tuple(ys: tuple[int, ...] | None, x: int) -> bool:
    return x in ys


def maybe_pair(ys: tuple[int, int] | None, x: int) -> bool:
    return x in ys


big = 10**30
wrap = 2**64 + 1  # (its low word is 1)
for x in [1, big, wrap, -wrap, 2**63 - 1, -(2**63)]:
    print(in_list([1, 2, 3], x), in_set({1, 4}, x), in_dict({1: "a"}, x), in_bools([False, True], x), in_range(range(10), x), in_tuple((1, 9), x), in_pair((1, 9), x))
    print(maybe_range(range(-5, 5), x), maybe_list([1, wrap], x), maybe_bools([True], x), maybe_tuple((1, 2**63 - 1), x), maybe_pair((1, -(2**63)), x))
for x in [1, big]:
    try:
        print(maybe_range(None, x))
    except TypeError as e:
        print("range:", e)
    try:
        print(maybe_list(None, x))
    except TypeError as e:
        print("list:", e)
    try:
        print(maybe_bools(None, x))
    except TypeError as e:
        print("bools:", e)
    try:
        print(maybe_tuple(None, x))
    except TypeError as e:
        print("tuple:", e)
    try:
        print(maybe_pair(None, x))
    except TypeError as e:
        print("pair:", e)
print(big in range(-(2**62), 2**62), wrap in [True], wrap not in {3}, 3 in (1, 3))


# A guaranteed miss must still evaluate every bound and check the step.
def bound(n: int) -> int:
    print("bound", n)
    return n


def direct(key: int | None, step: int) -> bool:
    return key in range(bound(-2), bound(2), bound(step))


def check_query(query: int | None) -> None:
    print(direct(query, 1))
    try:
        print(direct(query, 0))
    except ValueError as exc:
        print(exc)


check_query(big)
check_query(wrap)
check_query(None)
check_query(0)
