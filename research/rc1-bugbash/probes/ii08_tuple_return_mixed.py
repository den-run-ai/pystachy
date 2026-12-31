def stats(xs):
    if not xs:
        return 0, 0.0
    return len(xs), sum(xs) / len(xs)

print(stats([1, 2, 3]), stats([]))
