from graphlib import TopologicalSorter

deps = {"app": ["lib", "utils"], "lib": ["utils", "core"], "utils": ["core"], "core": [], "tests": ["app"]}
ts = TopologicalSorter()
for node, ds in deps.items():
    ts.add(node, *ds)
ts.prepare()
step = 0
while ts.is_active():
    ready = sorted(ts.get_ready())
    print(step, ready)
    for r in ready:
        ts.done(r)
    step += 1
