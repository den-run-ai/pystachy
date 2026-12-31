def pair(a, b):
    return f"{a}-{b}"

xs = [1, 2]
ys = ["a", "b"]
print(pair(*zip(xs, ys)))
