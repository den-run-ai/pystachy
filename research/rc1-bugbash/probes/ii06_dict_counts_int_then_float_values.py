def f(pairs):
    counts = {}
    for k, v in pairs:
        counts[k] = counts.get(k, 0) + v
    return counts

print(f([("a", 1), ("b", 2), ("a", 3)]))
print(f([("a", 1.5), ("a", 1)]))
