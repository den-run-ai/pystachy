def stats():
    xs = [1, 2, 3]
    xs.append(4.5)
    xs[0] += 0.25
    return xs, sum(xs), min(xs), max(xs)

print(stats())
