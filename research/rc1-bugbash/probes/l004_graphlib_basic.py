from graphlib import TopologicalSorter
ts = TopologicalSorter({"d": {"b", "c"}, "c": {"a"}, "b": {"a"}})
order = list(ts.static_order())
print(order[0], order[-1], len(order))
