class L(list[int]):
    def total(self) -> int:
        return sum(self)
xs: list[list[int]] = [[1, 2], L([3, 4]), []]
for x in xs:
    print(type(x).__name__, x, len(x), sum(x), isinstance(x, L))
a = xs[1]
a.append(5)
print(xs, xs[1] == [3, 4, 5], [3, 4, 5] in xs, xs.index([3, 4, 5]), xs.count([]))
if isinstance(a, L):
    print(a.total())
ys = sorted(xs, key=len)
print([type(y).__name__ for y in ys], ys)
