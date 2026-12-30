# xs = xs + ys and s = s | t on a list or set that is empty so far type it as xs += ys does.
def flatten(rows):
    out = []
    for r in rows:
        out = out + r
    return out


def union(parts):
    s = set()
    for p in parts:
        s = s | p
    return s


print(flatten([[1, 2], [3]]), sorted(union([{"b"}, {"a", "b"}])))
# (an item that reads the list itself does not type it: the fill after it does)
xs = []
xs = xs + [len(xs)]
xs.append(5)
print(xs)
