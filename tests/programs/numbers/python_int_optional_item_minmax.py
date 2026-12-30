# pystachy: python-int
# max() and min() of a promoting int and an int | None read straight from a container (64-bit
# storage) compare the values exactly, as CPython does, rather than narrowing the promoting int


def pick(big: int, k: int) -> None:
    ys: list[int | None] = [None, k]
    d: dict[str, int | None] = {"a": k, "n": None}
    t: tuple[int | None, int] = (k, 1)
    print(max(big, ys[1]), min(ys[1], big))
    print(min(big, ys[1]), max(ys[1], big))
    print(max(d["a"], big, 7), min(7, big, d["a"]))
    print(max(t[0], -big), min(-big, t[0]))
    print(max(big, ys[1], big * 2), min(big * 2, ys[1], -big))


def none(big: int) -> None:
    ys: list[int | None] = [None, 3]
    try:
        print(max(big, ys[0]))
    except TypeError as e:
        print("TypeError:", e)
    try:
        print(min(ys[0], big))
    except TypeError as e:
        print("TypeError:", e)
    try:
        print(max(ys[1], big, ys[0]))
    except TypeError as e:
        print("TypeError:", e)


def local(big: int, flag: bool) -> None:
    x: int | None = None
    if flag:
        x = 5
    print(max(big, x), min(x, big))


pick(2 ** 64, 65)
pick(10, 65)
pick(-(2 ** 70), 3)
none(2 ** 80)
local(2 ** 65, True)
try:
    local(2 ** 65, False)
except TypeError as e:
    print("TypeError:", e)
