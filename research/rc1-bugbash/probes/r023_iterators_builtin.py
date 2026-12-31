it = iter([1, 2, 3])
print(next(it), list(it), next(it, "end"))
print(list(reversed(range(4))), list(filter(None, [0, 1, "", "a"])), list(map(lambda x, y: x + y, [1, 2], [3, 4])))
