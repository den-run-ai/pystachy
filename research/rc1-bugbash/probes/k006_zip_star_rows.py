rows = [[1, 2, 3], [4, 5, 6]]
print(list(zip(*rows)))
cols = [list(c) for c in zip(*rows)]
print(cols, list(zip(*cols)))
