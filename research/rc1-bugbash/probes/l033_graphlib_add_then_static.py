from graphlib import TopologicalSorter
g: TopologicalSorter[str] = TopologicalSorter()
g.add("build", "fetch")
g.add("test", "build")
g.add("deploy", "test", "build")
print(list(g.static_order()))
