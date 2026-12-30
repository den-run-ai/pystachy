# d[k] = set() filled by d[k].add(v): a dict of sets.
def index(pairs):
    idx = {}
    for k, v in pairs:
        if k not in idx:
            idx[k] = set()
        idx[k].add(v)
    return idx


r = index([("a", 1), ("a", 2), ("b", 1), ("a", 1)])
print(sorted(r), sorted(r["a"]), sorted(r["b"]))
