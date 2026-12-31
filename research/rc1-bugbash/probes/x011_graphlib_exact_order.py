from graphlib import TopologicalSorter
for g in [{"b": ["a"], "c": ["a"], "d": ["b", "c"]}, {1: [2, 3], 2: [3], 3: []}, {"x": [], "y": [], "z": ["x"]}]:
    print(list(TopologicalSorter(g).static_order()))
