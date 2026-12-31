# pystachy: dynamic-any
vals = [1, "a", 2.5]
for t in ["{}", "{!r}", "{:>5}"]:
    print([t.format(v) for v in vals])
