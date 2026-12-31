from graphlib import TopologicalSorter
ts: TopologicalSorter[int] = TopologicalSorter()
ts.add(3, 1, 2)
ts.add(2, 1)
ts.prepare()
rounds = []
while ts.is_active():
    ready = sorted(ts.get_ready())
    rounds.append(ready)
    ts.done(*ready)
print(rounds)
