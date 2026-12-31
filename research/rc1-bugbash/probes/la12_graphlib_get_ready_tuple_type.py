from graphlib import TopologicalSorter
ts = TopologicalSorter({"b": ["a"]})
ts.prepare()
r = ts.get_ready()
print(type(r).__name__, r, ts.get_ready())
ts.done("a")
print(ts.get_ready())
