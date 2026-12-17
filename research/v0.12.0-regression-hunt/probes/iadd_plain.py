xs = [[1]]
a = xs[0]
xs[0] += [6]
d = {"k": [1]}
b = d["k"]
d["k"] += [7]
print(a, a is xs[0], b, b is d["k"])
