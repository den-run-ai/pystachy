xs: list[object] = [1, "a", 2.5, None, [1], (1, 2), {"k": 1}]
for x in xs:
    print(repr(x), type(x).__name__, x == 1, isinstance(x, int))
print(xs.index("a"), "a" in xs, xs.count(None), str(xs))
