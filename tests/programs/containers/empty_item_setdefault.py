# d.setdefault(k, []) on its own, then d[k].append(v): the fill types d, and setdefault's
# default takes the item type.
def build(pairs):
    d = {}
    for k, v in pairs:
        d.setdefault(k, [])
        d[k].append(v)
    return d


def graph(edges):
    g = {}
    for a, b in edges:
        g.setdefault(a, set())
        g[a].add(b)
    return g


print(build([("a", 1), ("b", 2), ("a", 3)]))
print(sorted(graph([(1, 2), (1, 3), (2, 1)]).items()))
