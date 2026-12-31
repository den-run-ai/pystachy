from graphlib import TopologicalSorter, CycleError
try:
    TopologicalSorter({"a": ["b"], "b": ["c"], "c": ["a"]}).prepare()
except CycleError as e:
    print(e.args[0], e.args[1])
