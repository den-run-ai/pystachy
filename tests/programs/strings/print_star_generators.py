# print() of starred generators whose items are not strs: each item's str, joined by sep (#2302).
# A sole star's generator runs once the keywords are evaluated, before print makes any str.
def g():
    yield 1
    yield 2


def sep() -> str:
    print("sep evaluated")
    return ","


def noisy():
    print("generator runs")
    yield 1.5
    yield 2.0


print(*(x * x for x in range(4)), sep=",")
print(*g())
print(*g(), sep=sep())
print(*noisy(), sep="|")
print("a", *(b for b in b"hi"), "z", end="!\n")
print(*{3}, *(t for t in [(1, "x")]), sep=";")
xs: tuple[int, ...] = tuple([4, 5])
print(*xs, *(x > 4 for x in xs))
print(*(s for s in "ab"), *([n] for n in range(2)))
print(*({k: v} for k, v in [("k", 1)]), *(n for n in [None, 7]))
