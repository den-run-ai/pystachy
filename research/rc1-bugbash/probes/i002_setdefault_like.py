def index(pairs):
    d = {}
    for k, v in pairs:
        if k not in d:
            d[k] = set()
        d[k].add(v)
    return {k: sorted(v) for k, v in d.items()}

print(index([("a", 1), ("b", 2), ("a", 3), ("a", 1)]))
