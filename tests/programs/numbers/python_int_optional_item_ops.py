# pystachy: python-int
# An operator whose operand is a promoting int and whose other operand is an int | None read
# straight from a list's item, a dict's value or a tuple's item (64-bit storage) computes exactly,
# as CPython does, rather than taking the promoting int as 64 bits (#2234).
def f(big: int, k: int) -> None:
    ys: list[int | None] = [None, k]
    print(big + ys[1])
    print(big * ys[1])
    print(big - ys[1], ys[1] - big, ys[1] + big, ys[1] * big)
    print(big // ys[1], big % ys[1], big / ys[1])
    print(big & ys[1], big | ys[1], big ^ ys[1])
    d: dict[str, int | None] = {"a": k}
    print(big + d["a"], d["a"] - big)
    t: tuple[int | None, int] = (k, 1)
    print(big * t[0])
    y = ys[1]
    print(big + y)
    total = big
    total += ys[1]
    print(total)


f(2 ** 64, 65)
f(-(2 ** 70), 3)
