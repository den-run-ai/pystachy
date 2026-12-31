from graphlib import TopologicalSorter, CycleError
ts = TopologicalSorter()
ts.add("a", "b")
try:
    ts.get_ready()
except ValueError as e:
    print("ValueError", e)
ts.prepare()
try:
    ts.add("c")
except ValueError as e:
    print("ValueError", e)
try:
    ts.done("zzz")
except ValueError as e:
    print("ValueError", e)
print(ts.get_ready(), ts.is_active())
