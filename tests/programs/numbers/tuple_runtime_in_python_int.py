# pystachy: python-int
# x in t for a tuple[int, ...] where x is a promoting int: only one that fits in 64 bits can equal
# an item of 64-bit storage
def has(ys: tuple[int, ...], x: int) -> bool:
    return x in ys


big = 10 ** 30
print(has((1, 2, 3), big), has((1, 2), 2), has((5,), 5), has((), 0), has((7, 8), 2 ** 64 + 7))
ys: tuple[int, ...] = tuple([3, 4])
print(3 in ys, 2 ** 70 in ys, 4 not in ys)
