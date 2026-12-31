xs = list(range(10))
xs[2:5] = [0]
xs[::3] = [9] * len(xs[::3])
del xs[-1:]
print(xs)
