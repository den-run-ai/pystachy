def windows(xs, k):
    out = []
    total = sum(xs[:k])
    out.append(total / k)
    for i in range(k, len(xs)):
        total += xs[i] - xs[i - k]
        out.append(total / k)
    return out

print(windows([1, 2, 3, 4, 5, 6], 3))
print(windows([10, 0, 10, 0], 2))
