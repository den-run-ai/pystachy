from graphlib import TopologicalSorter, CycleError
ts = TopologicalSorter({"a": {"b"}, "b": {"a"}})
try:
    list(ts.static_order())
except CycleError as e:
    print("cycle", sorted(e.args[1]))
