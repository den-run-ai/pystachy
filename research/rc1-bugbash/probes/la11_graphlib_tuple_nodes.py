from graphlib import TopologicalSorter
g = {(1, "b"): {(0, "a")}, (2, "c"): {(1, "b"), (0, "a")}}
print(list(TopologicalSorter(g).static_order()))
print(list(TopologicalSorter({}).static_order()))
