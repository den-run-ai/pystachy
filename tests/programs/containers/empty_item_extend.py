# The empty list item filled by extend(), +=, a slice assignment and set.update().
def by_extend(rows):
    d = {}
    for k, vs in rows:
        if k not in d:
            d[k] = []
        d[k].extend(vs)
    return d


def by_iadd(rows):
    d = {}
    for k, vs in rows:
        if k not in d:
            d[k] = []
        d[k] += vs
    return d


def by_slice(rows):
    d = {}
    for k, vs in rows:
        d[k] = []
        d[k][:] = vs
    return d


def by_update(rows):
    d = {}
    for k, vs in rows:
        if k not in d:
            d[k] = set()
        d[k].update(vs)
    return d


print(by_extend([("a", [1, 2]), ("b", [3]), ("a", [4])]))
print(by_iadd([("x", ["p"]), ("x", ["q", "r"])]))
print(by_slice([("s", [1.5, 2.5])]))
print(sorted(by_update([("u", [3, 1]), ("u", [1, 2])])["u"]))
