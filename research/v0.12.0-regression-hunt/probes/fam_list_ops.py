class L(list[int]):
    pass
xs: list[list[int]] = [L([3, 1, 2])]
xs.append([9])
xs.insert(0, L())
xs.extend([L([7]), [8]])
for x in xs:
    print(type(x).__name__, x)
xs[1].sort()
print(xs, xs.pop(), xs, len(xs))
y = xs[1] + [0]
print(type(y).__name__, y, xs[1] * 2, type(xs[1][:]).__name__)
xs.remove([])
print(xs, [type(x).__name__ for x in xs])
print(xs == [[1, 2, 3], [9], [7]], [[1, 2, 3]] == xs[:1])
